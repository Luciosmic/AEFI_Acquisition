"""
ADS131A04 Acquisition Adapter - Infrastructure Layer

Responsibility:
- Implement IAcquisitionPort interface
- Apply the hardware configuration (gain, OSR, Vref) held in ADCHardwareConfig
- Manage ADC hardware communication
- Convert raw ADC data to domain AefiVoltageMeasurement

Rationale:
- Separates domain logic from hardware details
- Allows domain to remain independent of specific ADC model
- Encapsulates hardware-specific calculations (gain, OSR, sampling rate)

Design:
- Hexagonal Architecture: Adapter pattern
- ADCHardwareConfig carries the ADC settings (gain, OSR, Vref)
- Quantization estimate: Vref / (2^N · Gain · √OSR); input-referred noise is set by OSR, not by the digital gain (datasheet SBAS590E 8.1)
- acquire_sample() = request_raw_sample() (serial round-trip, run by the MCU link process
  when streaming) + measurement_from_raw() (parsing and conversion, run by the application)
- measurement_from_raw() is where every reading becomes volts: the quadrature sign
  correction (IQuadratureSignCorrectionPort) is applied there, once, to the three
  quadrature voltages. Factor 1 until QuadratureSignCorrectionHandler gives the
  mounted conditioning board's declared sign (never corrected on a guess).
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Callable, Dict, Optional, Any, List, Tuple
import logging
import math
import time

from application.shared.ports.i_acquisition_port import IAcquisitionPort
from application.shared.ports.i_quadrature_sign_correction_port import IQuadratureSignCorrectionPort
from domain.shared_kernel.value_objects.acquisition.aefi_voltage_measurement import AefiVoltageMeasurement
import json
import os

logger = logging.getLogger(__name__)

# Under Python < 3.13 on Windows, datetime.now() reads GetSystemTimeAsFileTime: it advances by
# 1 to 15.6 ms depending on the system timer, coarser than one MCU round-trip (a few ms).
# The wall clock is read once (per process: the MCU link process has its own anchor), then
# time advances by perf_counter (QueryPerformanceCounter, 0.1 µs, monotonic). The anchor
# may be off by one tick and drifts by a few ppm from the system clock over a long session.
_WALL_CLOCK_ANCHOR = datetime.now()
_PERF_COUNTER_ANCHOR = time.perf_counter()


def precise_now() -> datetime:
    """Wall-clock time with the resolution of perf_counter: consecutive calls never tie."""
    return _WALL_CLOCK_ANCHOR + timedelta(seconds=time.perf_counter() - _PERF_COUNTER_ANCHOR)


@dataclass
class ADCHardwareConfig:
    """
    Hardware-specific ADC configuration.
    This is infrastructure, NOT domain.
    """
    channel_gains: Dict[int, int]  # Digital gains per channel (1,2,4,8,16), datasheet SBAS590E 9.6.2
    oversampling_ratio: int  # OSR (averaging done by ADC hardware)
    reference_voltage: float  # Vref (V)
    sampling_rate_hz: float  # Output data rate after decimation


class ADS131A04Adapter(IAcquisitionPort, IQuadratureSignCorrectionPort):
    """
    Infrastructure adapter for ADS131A04 ADC.
    Implements IAcquisitionPort interface.
    Translates domain concepts to hardware configuration via MCU serial communication.
    """
    
    # ADS131A04 specifications
    ADC_RESOLUTION_BITS = 24
    DEFAULT_VREF = 2.5  # Volts
    AVAILABLE_GAINS = [1, 2, 4, 8, 16]
    # OSR values from datasheet Table 30. Data Rate Settings
    AVAILABLE_OSR = [4096, 2048, 1024, 800, 768, 512, 400, 384, 256, 200, 192, 128, 96, 64, 48, 32]
    MAX_DATA_RATE_HZ = 128000  # Maximum output data rate
    _N_AVG_FILE_SETTLE_S = 1.0  # mcu_last_config.json younger than this is re-read at every sample
    
    def __init__(
        self,
        serial_communicator,
        n_avg_reader: Optional[Callable[[], int]] = None,
        clock: Optional[Callable[[], datetime]] = None,
    ):
        """
        Args:
            serial_communicator: mcu_serial_communicator (singleton)
            n_avg_reader: where the MCU averaging n_avg is read before each
                sample — defaults to mcu_last_config.json (re-read live, so a
                change from Hardware Config applies to the next sample). Tests
                inject an in-memory reader instead of touching the runtime config.
            clock: dates each sample when its reply comes back — defaults to
                precise_now(). Tests inject a fixed time.
        """
        self._clock = clock or precise_now
        self._serial = serial_communicator
        self._current_config: Optional[ADCHardwareConfig] = None
        self._last_n_avg = 1  # last value read successfully from the config file
        self._n_avg_file_key = None  # (mtime_ns, size) of the file _last_n_avg was read from
        self._read_n_avg = n_avg_reader or self._read_n_avg_from_config_file
        self._quadrature_factor = 1  # IQuadratureSignCorrectionPort: nothing corrected until told

    # -- IQuadratureSignCorrectionPort -------------------------------------------------

    def set_quadrature_correction_factor(self, factor: int) -> None:
        if factor not in (-1, 1):
            raise ValueError(f"quadrature correction factor must be -1 or +1, got {factor}")
        if factor != self._quadrature_factor:
            logger.info("Quadrature voltages now multiplied by %+d at the ADC reading", factor)
        self._quadrature_factor = factor

    def get_quadrature_correction_factor(self) -> int:
        return self._quadrature_factor

    def load_config(self, config_dict: dict) -> None:
        """
        Load hardware configuration from a dictionary (typically parsed from JSON).
        
        Args:
            config_dict: Dictionary containing ADC configuration.
        """
        try:
            # If config is nested under 'adc', unwrap it. Otherwise use as is.
            adc_config = config_dict.get("adc", config_dict)
            
            # Parse gains
            # JSON keys are strings ("1"), convert to int
            channels = adc_config["channels"]
            channel_gains = {}
            for ch_str, ch_settings in channels.items():
                channel_gains[int(ch_str)] = ch_settings["gain"]
            
            self._current_config = ADCHardwareConfig(
                channel_gains=channel_gains,
                oversampling_ratio=adc_config["oversampling_ratio"],
                reference_voltage=adc_config["reference_voltage"],
                # Calculate sampling rate based on OSR (approximate)
                sampling_rate_hz=self.MAX_DATA_RATE_HZ / adc_config["oversampling_ratio"]
            )
            logger.info("Configuration loaded: %s", self._current_config)

        except KeyError as e:
            logger.exception("Failed to load config: Missing key")
            raise ValueError(f"Invalid configuration format: Missing key {e}")
        except Exception as e:
            logger.exception("Failed to load config")
            raise e
    
    def acquire_sample(self) -> AefiVoltageMeasurement:
        """
        Acquire one voltage measurement sample via MCU.
        
        The ADC has already performed hardware averaging (OSR).
        The MCU performs additional software averaging (n_avg) before returning data.
        This returns one averaged sample.
        
        Returns:
            AefiVoltageMeasurement in domain language
            
        Raises:
            RuntimeError: If acquisition or parsing fails
        """
        response, timestamp = self.request_raw_sample()
        return self.measurement_from_raw(response, timestamp)

    def request_raw_sample(self) -> Tuple[str, datetime]:
        """One 'm<n_avg>' round-trip: (raw response line, time it came back).
        Needs no ADC configuration: the MCU link process runs it alone."""
        n_avg = self._read_n_avg()
        # Acquire via MCU: command 'm{n_avg}' (n_avg samples averaged by MCU)
        success, response = self._serial.send_command(f'm{n_avg}')
        timestamp = self._clock()
        if not success:
            logger.warning("Acquisition failed. Response: %s", response)
            raise RuntimeError(f"Acquisition failed: {response}")
        return response, timestamp

    def measurement_from_raw(self, response: str, timestamp: datetime) -> AefiVoltageMeasurement:
        """Parse a raw 'm<n>' response and convert it to volts."""
        # Parse response: tab-separated raw ADC codes (8 channels hardware, use first 6)
        try:
            raw_codes = [int(x) for x in response.split('\t') if x.strip()]
            
            if len(raw_codes) < 6:
                logger.warning("Not enough channels. Got %s", len(raw_codes))
                raise ValueError(f"Expected at least 6 channels, got {len(raw_codes)}")
            # Use only first 6 channels
            raw_codes = raw_codes[:6]
        except ValueError as e:
            logger.error("Parsing error: %s", e)
            raise RuntimeError(f"Failed to parse ADC data: {e}, response: '{response}'")
        
        # Convert raw codes to voltages; quadrature channels (2, 4, 6) get the sign correction
        q = self._quadrature_factor
        return AefiVoltageMeasurement(
            voltage_x_in_phase=self._convert_raw_to_volts(raw_codes[0], channel=1),
            voltage_x_quadrature=q * self._convert_raw_to_volts(raw_codes[1], channel=2),
            voltage_y_in_phase=self._convert_raw_to_volts(raw_codes[2], channel=3),
            voltage_y_quadrature=q * self._convert_raw_to_volts(raw_codes[3], channel=4),
            voltage_z_in_phase=self._convert_raw_to_volts(raw_codes[4], channel=5),
            voltage_z_quadrature=q * self._convert_raw_to_volts(raw_codes[5], channel=6),
            timestamp=timestamp,
            uncertainty_estimate_volts=self._estimate_uncertainty()
        )
    
    def _read_n_avg_from_config_file(self) -> int:
        """n_avg from mcu_last_config.json (1 if it never existed). The writer
        (MCUAdvancedConfigurator) truncates then writes: a read landing in
        between sees an empty file — keep the last value read, not 1, or that
        sample is silently acquired with n_avg=1 (seen 2026-10-02)."""
        mcu_config_path = os.path.join(".aefi_acquisition", "configs", "mcu_last_config.json")
        # Re-read only when the file changed: one open + json per point cost
        # ~0.22 ms (2026-11-27). A file younger than _N_AVG_FILE_SETTLE_S is
        # re-read every time, since mtime ticks can be coarse and two writes
        # in one tick would otherwise look like one.
        try:
            stat = os.stat(mcu_config_path)
        except OSError:
            return self._last_n_avg
        file_key = (stat.st_mtime_ns, stat.st_size)
        if file_key == self._n_avg_file_key and time.time() - stat.st_mtime > self._N_AVG_FILE_SETTLE_S:
            return self._last_n_avg
        try:
            if os.path.exists(mcu_config_path):
                with open(mcu_config_path, 'r') as f:
                    self._last_n_avg = int(json.load(f).get("n_avg", 1))
                    self._n_avg_file_key = file_key
        except (OSError, ValueError) as error:
            logger.warning(
                "MCU config unreadable (%s: %s), keeping last n_avg=%d", type(error).__name__, error, self._last_n_avg
            )
        return self._last_n_avg

    def _convert_raw_to_volts(self, raw_code: int, channel: int) -> float:
        """
        Convert raw 24-bit signed ADC code to volts.
        
        Args:
            raw_code: Raw ADC reading (24-bit signed integer [-8388608, 8388607])
            channel: Channel number (1-6)
        
        Returns:
            Voltage in volts
            
        Raises:
            ValueError: If raw_code out of valid 24-bit range
            RuntimeError: If ADC not configured
        """
        # Validate 24-bit signed range
        if not (-8388608 <= raw_code <= 8388607):
            raise ValueError(f"Invalid 24-bit ADC code: {raw_code}")
        
        if self._current_config is None:
            raise RuntimeError("ADC not configured")
        
        gain = self._current_config.channel_gains[channel]
        vref = self._current_config.reference_voltage
        
        # ADS131A04 conversion formula (datasheet)
        # V = (raw / 2^23) * (Vref / Gain)
        # 2^23 because 24-bit signed (one bit for sign)
        voltage = (raw_code / (2**23)) * (vref / gain)
        
        return voltage
    
    def _estimate_uncertainty(self) -> float:
        """
        Estimate current measurement uncertainty based on configuration.
        
        For now, this primarily estimates quantization uncertainty.
        Could be extended to include other uncertainty sources.
        
        Returns:
            Estimated measurement uncertainty in volts (±V)
        """
        if self._current_config is None:
            return 0.0
        
        vref = self._current_config.reference_voltage
        gain = list(self._current_config.channel_gains.values())[0]  # Assume same for all
        osr = self._current_config.oversampling_ratio
        
        # Uncertainty (quantization component) = Vref / (2^N · Gain · √OSR)
        uncertainty = vref / (2**self.ADC_RESOLUTION_BITS * gain * math.sqrt(osr))
        
        return uncertainty
    
    def is_ready(self) -> bool:
        """Check if ADC is ready for acquisition."""
        return self._current_config is not None
