"""
Mock: Excitation-Aware Acquisition Port

Responsibility:
    - Integrates acquisition and excitation systems seamlessly
    - Applies the physically-simulated field of the 4 excitation spheres,
      as read by the 8mm cube sensor (see CubeSensorFieldSimulator), to the
      in-phase acquisition components

Rationale:
    - Simulates the physical coupling between excitation and acquisition
    - After synchronous detection, signal characteristics are tied to excitation level
    - Frequency has no impact (processing occurs after synchronous detection)
    - No object-under-test is modeled (empty-bench baseline)
    - ExcitationMode sets the phase phi of S1/S2 (DDS2) relative to S3/S4
      (DDS1, the synchronous detection reference) — same phase pairs as
      AdapterExcitationConfigurationAD9106: Y_DIR 0°, X_DIR 180°,
      CIRCULAR_PLUS 90°, CIRCULAR_MINUS 270°. The field is linear in the
      levels: in-phase = S3/S4 + cos(phi)·S1/S2, quadrature = sin(phi)·S1/S2.
      On the ideal square, Y_DIR gives a field along +y^sources, X_DIR along
      +x^sources.
    - The simulated conditioning board outputs sign*Q whatever the catalog
      declares (its wiring is a physical fact), and the ADC reading correction
      multiplies what it outputs: a wrong or missing declared sign shows as -Q
      here exactly as on the bench

Design:
    - Wraps an IAcquisitionPort to intercept measurements
    - Observes excitation changes via IExcitationPort or direct parameter updates
    - Delegates the field computation (including sensor orientation and finite-
      size face averaging) entirely to CubeSensorFieldSimulator
"""

import logging
import math
from typing import Optional

from application.shared.ports.i_acquisition_port import IAcquisitionPort
from application.shared.ports.i_quadrature_sign_correction_port import IQuadratureSignCorrectionPort
from application.shared.excitation_configuration_service.ports.i_excitation_port import IExcitationPort
from domain.shared_kernel.value_objects.acquisition.aefi_voltage_measurement import AefiVoltageMeasurement
from domain.shared_kernel.excitation.value_objects.excitation_parameters import ExcitationParameters
from domain.shared_kernel.excitation.value_objects.excitation_mode import ExcitationMode
from infrastructure.mocks.cube_sensor_field_simulator import CubeSensorFieldSimulator

logger = logging.getLogger(__name__)

# Phase of S1/S2 (DDS2) relative to S3/S4 (DDS1), from the AD9106 adapter's
# (DDS1, DDS2) phase pairs. ponytail: CUSTOM keeps whatever phases the
# hardware has, unknown here — simulated as 0°. Q = +sin(phi): what a lock-in whose Q reference
# leads the I reference by 90° (DDS3 = DDS4 + 90°) reads of cos(wt + phi), i.e. Im of the e^{+jwt}
# phasor (excitation_aware_quadrature_sign_test.py); the board's own sign comes on top.
_S1_S2_PHASE_DEGREES = {
    ExcitationMode.Y_DIR: 0.0,
    ExcitationMode.X_DIR: 180.0,
    ExcitationMode.CIRCULAR_PLUS: 90.0,
    ExcitationMode.CIRCULAR_MINUS: 270.0,
}


class ExcitationAwareAcquisitionPort(IAcquisitionPort):
    """
    Mock acquisition port that applies the excitation spheres' simulated
    field (as read by the cube sensor) to measurements.

    Usage:
        base_port = RandomNoiseAcquisitionPort()
        excitation_port = MockExcitationPort()
        aware_port = ExcitationAwareAcquisitionPort(base_port, excitation_port)

        excitation_port.apply_excitation(ExcitationParameters(...))
        measurement = aware_port.acquire_sample()
    """

    def __init__(
        self,
        base_acquisition_port: IAcquisitionPort,
        excitation_port: Optional[IExcitationPort] = None,
        field_simulator: Optional[CubeSensorFieldSimulator] = None,
        simulated_board_quadrature_sign: int = 1,
        quadrature_sign_correction: Optional[IQuadratureSignCorrectionPort] = None,
    ):
        """
        Args:
            base_acquisition_port: Base acquisition port to wrap
            excitation_port: Optional excitation port to observe (if None, use manual updates)
            field_simulator: Optional injected simulator (defaults to loading
                .aefi_acquisition/configs/aefi_device_config.json)
            simulated_board_quadrature_sign: sign the simulated conditioning board
                gives its quadrature outputs (-1: P and N pins swapped)
            quadrature_sign_correction: the ADC reading whose factor multiplies
                what the board outputs (None: no correction). The base
                measurement already went through it.
        """
        self._base_port = base_acquisition_port
        self._excitation_port = excitation_port
        self._board_quadrature_sign = simulated_board_quadrature_sign
        self._quadrature_sign_correction = quadrature_sign_correction
        self._field_simulator = field_simulator or CubeSensorFieldSimulator.from_default_config()

        # Current excitation state (tracked manually if no port provided)
        self._current_excitation: Optional[ExcitationParameters] = None

        logger.info(
            "ExcitationAwareAcquisitionPort initialized (excitation_port=%s, field_simulator=%s)",
            "external" if excitation_port is not None else "manual-tracking",
            type(self._field_simulator).__name__,
        )

    def acquire_sample(self) -> AefiVoltageMeasurement:
        """Acquire a sample and apply the simulated excitation field."""
        base_measurement = self._base_port.acquire_sample()

        excitation = self._get_current_excitation()
        if not excitation:
            return base_measurement

        phi = math.radians(_S1_S2_PHASE_DEGREES.get(excitation.mode, 0.0))
        level_s1_s2 = excitation.level_s1_s2.value
        in_phase = self._field_simulator.compute_axis_voltages(
            level_s1_s2 * math.cos(phi), excitation.level_s3_s4.value
        )
        # Rounded so X_DIR/Y_DIR (sin = ±1e-16) add no quadrature at all.
        quadrature_weight = round(math.sin(phi), 12)
        quadrature = (
            self._field_simulator.compute_axis_voltages(level_s1_s2 * quadrature_weight, 0.0)
            if quadrature_weight and level_s1_s2
            else (0.0, 0.0, 0.0)
        )
        if not any(in_phase) and not any(quadrature):
            return base_measurement

        # What the ADC reads (board sign), then what its reading corrects (factor).
        sign = self._board_quadrature_sign
        if self._quadrature_sign_correction is not None:
            sign *= self._quadrature_sign_correction.get_quadrature_correction_factor()
        return self._apply_offset_to_measurement(base_measurement, in_phase, tuple(sign * q for q in quadrature))

    def is_ready(self) -> bool:
        """Check if base acquisition port is ready."""
        return self._base_port.is_ready()

    def get_quantification_noise(self) -> float:
        """Get quantification noise from base port."""
        if hasattr(self._base_port, 'get_quantification_noise'):
            return self._base_port.get_quantification_noise()
        return 0.0

    def set_excitation_parameters(self, params: ExcitationParameters) -> None:
        """Manually set excitation parameters (if not using excitation port)."""
        self._current_excitation = params
        logger.info(
            "Manual excitation parameters updated (level_s1_s2=%s, level_s3_s4=%s)",
            params.level_s1_s2.value,
            params.level_s3_s4.value,
        )

    def _get_current_excitation(self) -> Optional[ExcitationParameters]:
        """Get current excitation parameters from port or manual tracking."""
        if self._excitation_port and hasattr(self._excitation_port, 'last_parameters'):
            return self._excitation_port.last_parameters
        return self._current_excitation

    @staticmethod
    def _apply_offset_to_measurement(
        measurement: AefiVoltageMeasurement,
        in_phase,
        quadrature,
    ) -> AefiVoltageMeasurement:
        """
        Add the simulated field (already in Sensor Frame — see
        CubeSensorFieldSimulator), split into in-phase and quadrature
        (x, y, z) triplets, to a voltage measurement.
        """
        return AefiVoltageMeasurement(
            voltage_x_in_phase=measurement.voltage_x_in_phase + in_phase[0],
            voltage_x_quadrature=measurement.voltage_x_quadrature + quadrature[0],
            voltage_y_in_phase=measurement.voltage_y_in_phase + in_phase[1],
            voltage_y_quadrature=measurement.voltage_y_quadrature + quadrature[1],
            voltage_z_in_phase=measurement.voltage_z_in_phase + in_phase[2],
            voltage_z_quadrature=measurement.voltage_z_quadrature + quadrature[2],
            timestamp=measurement.timestamp,
            uncertainty_estimate_volts=measurement.uncertainty_estimate_volts,
            std_dev_x_in_phase=measurement.std_dev_x_in_phase,
            std_dev_x_quadrature=measurement.std_dev_x_quadrature,
            std_dev_y_in_phase=measurement.std_dev_y_in_phase,
            std_dev_y_quadrature=measurement.std_dev_y_quadrature,
            std_dev_z_in_phase=measurement.std_dev_z_in_phase,
            std_dev_z_quadrature=measurement.std_dev_z_quadrature,
        )
