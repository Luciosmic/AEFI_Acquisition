"""The plot of the Frequency Sweep panel: raw amplitude and phase, or the
change relative to the active reference, in %."""

from PySide6.QtWidgets import QApplication

from interface.presenters.frequency_sweep_presenter import FrequencyPointViewModel
from interface.widgets.panels.frequency_sweep_panel import FrequencySweepPanel


def _panel_with(points) -> FrequencySweepPanel:
    QApplication.instance() or QApplication([])
    panel = FrequencySweepPanel()
    for point in points:
        panel.add_point(point)
    panel._plot()
    return panel


def test_a_sweep_related_to_the_reference_plots_in_phase_and_quadrature_in_percent():
    points = [
        FrequencyPointViewModel(f, (1.0, 0.01, 0.5), (0.0, 0.0, 90.0), (10.0, None, -1.0), (2.0, None, 0.5))
        for f in (100.0, 1000.0)
    ]
    top, bottom = _panel_with(points).figure.axes

    assert top.get_ylabel() == "en phase avec la référence (%)"
    assert bottom.get_ylabel() == "quadrature (%)"
    assert [line.get_label() for line in top.get_lines()] == ["X", "Z"]  # Y weak in the reference
    assert list(top.get_lines()[0].get_ydata()) == [10.0, 10.0]
    assert list(bottom.get_lines()[1].get_ydata()) == [0.5, 0.5]
    assert top.get_xscale() == "log"


def test_a_sweep_without_reference_plots_raw_amplitude_and_phase():
    top, bottom = _panel_with([FrequencyPointViewModel(100.0, (1.0, 2.0, 3.0), (0.0, 10.0, 20.0))]).figure.axes

    assert top.get_ylabel() == "amplitude (V)"
    assert bottom.get_ylabel() == "phase (°)"
    assert [line.get_label() for line in top.get_lines()] == ["X", "Y", "Z"]
