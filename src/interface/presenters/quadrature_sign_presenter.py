"""
Quadrature sign presenter — tells the operator when the quadrature read by the
ADC is NOT corrected (see quadrature_sign_presenter_intention.md).
"""

import logging
from typing import Callable

from PySide6.QtCore import QObject, Signal

from application.test_bench_configuration.quadrature_sign_correction_handler.dtos.quadrature_sign_correction_status_dto import (
    QuadratureSignCorrectionStatusDTO,
)
from application.test_bench_configuration.quadrature_sign_correction_handler.quadrature_sign_correction_handler import (
    QUADRATURE_SIGN_CORRECTION_CHANGED_TOPIC,
)
from domain.shared_kernel.events.i_domain_event_bus.i_domain_event_bus import IDomainEventBus

logger = logging.getLogger(__name__)


def warning_text(status: QuadratureSignCorrectionStatusDTO) -> str:
    """The banner text, "" when the correction rests on a declared sign."""
    if status.is_declared:
        return ""
    board = f"« {status.conditioning_board_name} »" if status.conditioning_board_name else "(aucune carte montée)"
    where = f"\nÀ déclarer : {status.where_to_enter}." if status.where_to_enter else ""
    return (
        f"Quadrature NON corrigée : la carte de conditionnement {board} ne déclare pas le signe de sa voie en "
        f"quadrature. Les mesures gardent le signe de la carte (convention e^(+jωt) non garantie).{where}"
    )


class QuadratureSignPresenter(QObject):
    warning_changed = Signal(str)  # "" = no warning

    def __init__(
        self, get_status: Callable[[], QuadratureSignCorrectionStatusDTO], event_bus: IDomainEventBus
    ) -> None:
        super().__init__()
        self._get_status = get_status
        event_bus.subscribe(QUADRATURE_SIGN_CORRECTION_CHANGED_TOPIC, self.refresh)

    def refresh(self, _event=None) -> None:
        self.warning_changed.emit(warning_text(self._get_status()))
