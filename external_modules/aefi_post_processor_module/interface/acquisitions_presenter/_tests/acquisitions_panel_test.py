"""The humble Acquisitions panel: selecting a row by its folder name reports it as a click would."""

from ...acquisitions_panel.acquisitions_panel import AcquisitionsPanel
from ..acquisitions_presenter import AcquisitionRow


def _row(name):
    return AcquisitionRow(name, "—", "09/12/2026 10:10", "pas à pas", "fond", "5 mm", "traitée", "")


def test_selecting_an_acquisition_selects_its_row_alone_and_reports_it(qtbot):
    panel = AcquisitionsPanel()
    qtbot.addWidget(panel)
    panel.set_rows([_row("a"), _row("b"), _row("c")])
    panel.select("a")

    with qtbot.waitSignal(panel.selection_changed) as reported:
        panel.select("c")

    assert reported.args == [["c"]]
    assert sorted({i.row() for i in panel.table.selectedIndexes()}) == [2]


def test_an_unknown_acquisition_changes_nothing(qtbot):
    panel = AcquisitionsPanel()
    qtbot.addWidget(panel)
    panel.set_rows([_row("a")])

    with qtbot.assertNotEmitted(panel.selection_changed):
        panel.select("absent")
