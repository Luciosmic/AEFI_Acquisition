"""QuadratureSignPresenter + ScanControlPanel: the "quadrature not corrected" banner."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from application.test_bench_configuration.quadrature_sign_correction_handler.dtos.quadrature_sign_correction_status_dto import (
    QuadratureSignCorrectionStatusDTO,
)
from domain.shared_kernel.events.quadrature_sign_correction_changed.quadrature_sign_correction_changed import (
    QuadratureSignCorrectionChanged,
)
from infrastructure.in_memory_event_bus.in_memory_event_bus import InMemoryEventBus
from interface.presenters.quadrature_sign_presenter import QuadratureSignPresenter, warning_text
from interface.widgets.panels.scan_control_panel import ScanControlPanel

DECLARED = QuadratureSignCorrectionStatusDTO(
    applied_factor=-1, declared_sign=-1, conditioning_board_name="aefi-conditionnement-differential-v1"
)
UNDECLARED = QuadratureSignCorrectionStatusDTO(
    conditioning_board_name="Final_v4_ASSOCE", where_to_enter="panneau « Configuration du banc »"
)


def _setup(status):
    QApplication.instance() or QApplication([])
    current = {"status": status}
    bus = InMemoryEventBus()
    presenter = QuadratureSignPresenter(lambda: current["status"], bus)
    panel = ScanControlPanel()
    presenter.warning_changed.connect(panel.set_quadrature_sign_warning)
    return current, bus, presenter, panel


def test_a_declared_sign_shows_no_warning():
    assert warning_text(DECLARED) == ""


def test_an_undeclared_sign_names_the_board_and_where_to_declare_it():
    text = warning_text(UNDECLARED)

    assert "NON corrigée" in text and "Final_v4_ASSOCE" in text and "Configuration du banc" in text


def test_no_board_mounted_says_so():
    assert "aucune carte montée" in warning_text(QuadratureSignCorrectionStatusDTO())


def test_the_scan_panel_shows_the_banner_when_nothing_is_declared_without_blocking_start():
    _current, _bus, presenter, panel = _setup(UNDECLARED)

    presenter.refresh()

    assert panel.lbl_quadrature_sign_warning.isVisibleTo(panel)
    assert "Final_v4_ASSOCE" in panel.lbl_quadrature_sign_warning.text()
    assert panel.btn_start.isEnabled()


def test_declaring_the_sign_hides_the_banner_on_the_event():
    current, bus, presenter, panel = _setup(UNDECLARED)
    presenter.refresh()

    current["status"] = DECLARED
    bus.publish(
        "quadraturesigncorrectionchanged",
        QuadratureSignCorrectionChanged(conditioning_board_name="x", declared_sign=-1, applied_factor=-1),
    )

    assert not panel.lbl_quadrature_sign_warning.isVisibleTo(panel)
