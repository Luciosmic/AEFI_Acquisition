"""
ADS131A04 Continuous Acquisition Adapter

See adapter_aefi_acquisition_ads131a04_intention.md.
"""

from __future__ import annotations

import logging
import threading
import time
from uuid import uuid4, UUID
from typing import Optional

from application.shared.aefi_acquisition_service.ports.i_aefi_acquisition_executor import (
    IAefiAcquisitionExecutor,
    AefiAcquisitionConfig,
)
from application.shared.ports.i_acquisition_port import IAcquisitionPort
from domain.shared_kernel.events.i_domain_event_bus.i_domain_event_bus import IDomainEventBus
from domain.shared_kernel.events.aefi_voltage_sample_acquired.aefi_voltage_sample_acquired import (
    AefiVoltageSampleAcquired,
)
from domain.shared_kernel.events.aefi_voltage_reading_started.aefi_voltage_reading_started import (
    AefiVoltageReadingStarted,
)
from domain.shared_kernel.events.aefi_voltage_reading_failed.aefi_voltage_reading_failed import (
    AefiVoltageReadingFailed,
)
from domain.shared_kernel.events.aefi_voltage_reading_stopped.aefi_voltage_reading_stopped import (
    AefiVoltageReadingStopped,
)

logger = logging.getLogger(__name__)

_STREAM_POLL_S = 0.2  # how often the stream reader checks the stop flag when no sample comes


class AdapterAefiAcquisitionAds131a04(IAefiAcquisitionExecutor):
    """
    Adapter for continuous acquisition using ADS131A04.
    """

    def __init__(self, event_bus: IDomainEventBus, link=None) -> None:
        """`link`: the MCU link process (McuLinkProcessCommunicator). Given, the
        acquisition loop runs in that process and this thread only converts and
        publishes; absent (simulated transport), the loop runs in this thread."""
        self._event_bus = event_bus
        self._link = link
        self._thread: Optional[threading.Thread] = None
        self._stop_flag = threading.Event()
        self._current_acquisition_id: Optional[UUID] = None

    def start(self, config: AefiAcquisitionConfig, acquisition_port: IAcquisitionPort) -> None:
        """
        Start continuous acquisition.
        """
        if self._thread and self._thread.is_alive():
            return

        self._stop_flag.clear()
        self._current_acquisition_id = uuid4()
        target = self._stream_worker if self._link is not None else self._worker
        self._thread = threading.Thread(
            target=target,
            args=(self._current_acquisition_id, config, acquisition_port),
            daemon=True,
            name="ADS131A04_Acquisition_Thread"
        )
        self._thread.start()

    def stop(self) -> None:
        """Stop continuous acquisition."""
        self._stop_flag.set()
        if self._thread:
            self._thread.join(timeout=2.0)
            self._thread = None

    def is_running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def _stream_worker(
        self,
        acquisition_id: UUID,
        config: AefiAcquisitionConfig,
        acquisition_port: IAcquisitionPort,
    ) -> None:
        """Reads the samples the link process acquires: a late read here
        delays a sample, never its acquisition nor its timestamp."""
        logger.info("Stream reader started. ID: %s", acquisition_id)
        self._event_bus.publish("aefivoltagereadingstarted", AefiVoltageReadingStarted(acquisition_id=acquisition_id))
        t0 = time.time()
        index = 0
        try:
            self._link.start_stream()
            while not self._stop_flag.is_set():
                if config.max_duration_s is not None and (time.time() - t0) > config.max_duration_s:
                    logger.info("Max duration reached.")
                    break
                raw = self._link.next_raw_sample(_STREAM_POLL_S)
                if raw is None:
                    continue
                sample = acquisition_port.measurement_from_raw(*raw)
                self._event_bus.publish("aefivoltagesampleacquired", AefiVoltageSampleAcquired(
                    acquisition_id=acquisition_id, sample_index=index, sample=sample,
                ))
                index += 1
        except Exception as e:
            logger.exception("Stream failed")
            self._event_bus.publish("aefivoltagereadingfailed", AefiVoltageReadingFailed(
                acquisition_id=acquisition_id, reason=str(e),
            ))
        finally:
            try:
                self._link.stop_stream()
            except Exception:
                logger.exception("Could not stop the MCU link stream")
            logger.info("Stream reader stopping.")
            self._event_bus.publish("aefivoltagereadingstopped", AefiVoltageReadingStopped(acquisition_id=acquisition_id))

    def _worker(
        self,
        acquisition_id: UUID,
        config: AefiAcquisitionConfig,
        acquisition_port: IAcquisitionPort,
    ) -> None:
        """In-process acquisition loop (simulated transport only)."""
        logger.info("Worker started. ID: %s", acquisition_id)
        started_event = AefiVoltageReadingStarted(acquisition_id=acquisition_id)
        self._event_bus.publish("aefivoltagereadingstarted", started_event)

        # Best-effort: acquire back-to-back at whatever rate the serial link
        # allows. The ADC round-trip (OSR x n_avg, set in hardware advanced
        # config) dominates timing by orders of magnitude, so no software
        # pacing is added here.
        t0 = time.time()
        index = 0

        try:
            while not self._stop_flag.is_set():
                # Check duration limit
                if config.max_duration_s is not None and (time.time() - t0) > config.max_duration_s:
                    logger.info("Max duration reached.")
                    break

                try:
                    sample = acquisition_port.acquire_sample()
                except Exception as e:
                    logger.exception("Error acquiring sample")
                    raise e

                # Publish event
                event = AefiVoltageSampleAcquired(
                    acquisition_id=acquisition_id,
                    sample_index=index,
                    sample=sample,
                )
                self._event_bus.publish("aefivoltagesampleacquired", event)

                index += 1

        except Exception as e:
            logger.exception("Loop failed")
            error_event = AefiVoltageReadingFailed(
                acquisition_id=acquisition_id,
                reason=str(e)
            )
            self._event_bus.publish("aefivoltagereadingfailed", error_event)
        finally:
            logger.info("Worker stopping.")
            stop_event = AefiVoltageReadingStopped(acquisition_id=acquisition_id)
            self._event_bus.publish("aefivoltagereadingstopped", stop_event)
