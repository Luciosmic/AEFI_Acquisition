import logging
from typing import Optional

from application.shared.ports.i_quadrature_sign_correction_port import IQuadratureSignCorrectionPort
from application.test_bench_configuration.hardware_component_service.i_api_hardware_component_service import (
    IApiHardwareComponentService,
)
from application.test_bench_configuration.quadrature_sign_correction_handler.dtos.quadrature_sign_correction_status_dto import (
    QuadratureSignCorrectionStatusDTO,
)
from domain.shared_kernel.events.i_domain_event_bus.i_domain_event_bus import IDomainEventBus
from domain.shared_kernel.events.quadrature_sign_correction_changed.quadrature_sign_correction_changed import (
    QuadratureSignCorrectionChanged,
)
from domain.test_bench_configuration.value_objects.hardware_component_kind.hardware_component_kind import (
    HardwareComponentKind,
)
from domain.test_bench_configuration.value_objects.quadrature_sign_correction.quadrature_sign_correction import (
    QuadratureSignCorrection,
)

logger = logging.getLogger(__name__)

QUADRATURE_SIGN_CORRECTION_CHANGED_TOPIC = "quadraturesigncorrectionchanged"
SIGN_KEY = "quadrature_output_sign"
WHERE_TO_ENTER = (
    "panneau « Configuration du banc », onglet « Électronique » > « Carte électronique de conditionnement », "
    "grandeur « Signe de la voie en quadrature », puis monter la carte"
)
# Facts that can change the sign: the board's characterization and which board is mounted.
RE_EVALUATION_TOPICS = ("hardwarecomponentcharacterized", "hardwarecomponentmounted")
SCAN_STARTED_TOPIC = "scanstarted"
SCAN_ENDED_TOPICS = ("scancompleted", "scanfailed", "scancancelled")


class QuadratureSignCorrectionHandler:
    """Applique à la lecture de l'ADC le signe de la voie en quadrature déclaré par
    la carte de conditionnement montée (voir quadrature_sign_correction_handler_intention.md)."""

    def __init__(
        self,
        hardware_components: IApiHardwareComponentService,
        correction_port: IQuadratureSignCorrectionPort,
        event_bus: IDomainEventBus,
    ) -> None:
        self._components = hardware_components
        self._port = correction_port
        self._event_bus = event_bus
        self._status: Optional[QuadratureSignCorrectionStatusDTO] = None
        self._scan_running = False
        self._deferred = False
        for topic in RE_EVALUATION_TOPICS:
            event_bus.subscribe(topic, self._on_board_input_changed)
        event_bus.subscribe(SCAN_STARTED_TOPIC, self._on_scan_started)
        for topic in SCAN_ENDED_TOPICS:
            event_bus.subscribe(topic, self._on_scan_ended)

    # -- command ------------------------------------------------------------------

    def apply_current_sign(self) -> QuadratureSignCorrectionStatusDTO:
        """Give the ADC reading the factor of the mounted conditioning board: its
        declared sign, or 1 when none is declared (warned, never guessed). Never
        during a scan: its points would mix two conventions — deferred to its end."""
        logger.info("QuadratureSignCorrectionHandler: Command apply current quadrature sign")
        if self._scan_running:
            self._deferred = True
            logger.warning(
                "QuadratureSignCorrectionHandler: quadrature sign change NOT applied during the scan "
                "(its points would mix two conventions) — applied when the scan ends"
            )
            return self.get_status()

        board = self._components.get_mounted_component(HardwareComponentKind.CONDITIONING_ELECTRONICS_BOARD.value)
        board_name = board.component_name if board else None
        correction = QuadratureSignCorrection.from_declared(board.values.get(SIGN_KEY) if board else None)
        status = QuadratureSignCorrectionStatusDTO(
            applied_factor=correction.factor,
            declared_sign=correction.declared_sign,
            conditioning_board_name=board_name,
            where_to_enter=None if correction.is_declared else WHERE_TO_ENTER,
        )
        self._port.set_quadrature_correction_factor(correction.factor)
        if status == self._status:
            logger.info("QuadratureSignCorrectionHandler: factor %+d already applied. Doing nothing.", status.applied_factor)
            return status
        self._status = status
        if correction.is_declared:
            logger.info(
                "QuadratureSignCorrectionHandler: quadrature voltages multiplied by %+d (board '%s' declares %+d)",
                status.applied_factor, board_name, correction.declared_sign,
            )
        else:
            logger.warning(
                "QuadratureSignCorrectionHandler: board %s declares no quadrature output sign — quadrature NOT "
                "corrected (convention e^{+jwt} not guaranteed). Declare it: %s",
                f"'{board_name}'" if board_name else "(none mounted)", WHERE_TO_ENTER,
            )
        self._event_bus.publish(
            QUADRATURE_SIGN_CORRECTION_CHANGED_TOPIC,
            QuadratureSignCorrectionChanged(
                conditioning_board_name=board_name,
                declared_sign=correction.declared_sign,
                applied_factor=correction.factor,
            ),
        )
        return status

    # -- query --------------------------------------------------------------------

    def get_status(self) -> QuadratureSignCorrectionStatusDTO:
        """The correction applied now (before the first evaluation: none, nothing declared)."""
        return self._status or QuadratureSignCorrectionStatusDTO(where_to_enter=WHERE_TO_ENTER)

    # -- events -------------------------------------------------------------------

    def _on_board_input_changed(self, event: Optional[object] = None) -> None:
        logger.info("QuadratureSignCorrectionHandler: %s received, re-evaluating the sign", type(event).__name__)
        self.apply_current_sign()

    def _on_scan_started(self, event: Optional[object] = None) -> None:
        self._scan_running = True

    def _on_scan_ended(self, event: Optional[object] = None) -> None:
        self._scan_running = False
        if self._deferred:
            self._deferred = False
            self.apply_current_sign()
