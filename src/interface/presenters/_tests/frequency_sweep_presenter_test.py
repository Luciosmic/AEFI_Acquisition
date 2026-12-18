"""Unit tests for FrequencySweepPresenter."""

import math
import unittest

from application.frequency_sweep.frequency_sweep_service.dtos.frequency_sweep_dtos import (
    FrequencyPointDTO,
    FrequencySweepResultDTO,
    InstrumentReferenceStateDTO,
)
from application.frequency_sweep.frequency_sweep_service.i_api_frequency_sweep_service import IApiFrequencySweepService
from interface.presenters.frequency_sweep_presenter import FrequencySweepPresenter


class FakeFrequencySweepService(IApiFrequencySweepService):
    """Hand-written stub: records requests, state-based assertions."""

    def __init__(self):
        self.output_port = None
        self.requests = []
        self.stops = 0

    def set_output_port(self, output_port):
        self.output_port = output_port

    def start_sweep(self, request):
        self.requests.append(request)

    def stop_sweep(self):
        self.stops += 1

    reference_state = InstrumentReferenceStateDTO(last_reference=None, active_reference=None)
    reference_commands: list = []

    def use_last_instrument_reference_for_scans(self):
        self.reference_commands = self.reference_commands + ["use"]

    def stop_using_instrument_reference_for_scans(self):
        self.reference_commands = self.reference_commands + ["stop"]

    def get_instrument_reference_state(self):
        return self.reference_state


class TestFrequencySweepPresenter(unittest.TestCase):
    def setUp(self):
        self.service = FakeFrequencySweepService()
        self.presenter = FrequencySweepPresenter(self.service)
        self.messages, self.running, self.points = [], [], []
        self.presenter.status_message.connect(self.messages.append)
        self.presenter.running_changed.connect(self.running.append)
        self.presenter.point_measured.connect(self.points.append)

    def test_reference_state_drives_the_text_and_the_two_buttons(self):
        views = []
        self.presenter.instrument_reference_changed.connect(views.append)

        self.presenter.present_instrument_reference_state(InstrumentReferenceStateDTO(None, None))
        self.presenter.present_instrument_reference_state(InstrumentReferenceStateDTO("réf A", None))
        self.presenter.present_instrument_reference_state(InstrumentReferenceStateDTO("réf A", "réf A"))

        self.assertEqual([(v.can_use, v.can_stop) for v in views], [(False, False), (True, False), (False, True)])
        self.assertIn("réf A", views[2].text)
        self.assertIn("Soustraite", views[2].text)

    def test_reference_buttons_are_forwarded(self):
        self.presenter.on_use_reference_requested()
        self.presenter.on_stop_reference_requested()
        self.assertEqual(self.service.reference_commands, ["use", "stop"])

    def test_registers_itself_as_output_port(self):
        self.assertIs(self.service.output_port, self.presenter)

    def test_start_forwards_the_panel_fields_as_a_request(self):
        self.presenter.on_start_requested({
            "role": "background", "start_hz": 10.0, "stop_hz": 1000.0, "points_per_decade": 5, "frequency_list_hz": None,
            "samples_per_frequency": 20, "table_height_mm": 42.5, "operator_name": "Luis", "operator_id": "op-1",
        })
        (request,) = self.service.requests
        self.assertEqual((request.role, request.table_height_mm, request.points_per_decade), ("background", 42.5, 5))
        self.assertEqual(self.running, [True])

    def test_a_point_is_shown_as_amplitude_and_phase_per_axis(self):
        self.presenter.present_frequency_point_measured(
            FrequencyPointDTO(0, 100.0, 3, (3.0, 0.0, 0.0, 4.0, 1.0, 0.0), (0.0,) * 6, None)
        )
        (view,) = self.points
        self.assertEqual(view.frequency_hz, 100.0)
        self.assertAlmostEqual(view.amplitude_v[0], 5.0)
        self.assertAlmostEqual(view.phase_deg[1], 90.0)

    def _measure_phase(self, frequency_hz, phase_deg):
        """One point whose Z axis has unit amplitude at `phase_deg`."""
        i, q = math.cos(math.radians(phase_deg)), math.sin(math.radians(phase_deg))
        self.presenter.present_frequency_point_measured(
            FrequencyPointDTO(0, frequency_hz, 3, (1.0, 1.0, i, 0.0, 0.0, q), (0.0,) * 6, None)
        )
        return self.points[-1].phase_deg[2]

    def test_a_phase_crossing_180_degrees_is_unwrapped_instead_of_jumping(self):
        # Bench sweep of 2026-12-09: Z drifted from -170 deg through -180 deg.
        self.assertAlmostEqual(self._measure_phase(1e4, -170.0), -170.0)
        self.assertAlmostEqual(self._measure_phase(2e4, -178.0), -178.0)
        self.assertAlmostEqual(self._measure_phase(2.5e4, 178.0), -182.0)  # atan2 gives +178
        self.assertAlmostEqual(self._measure_phase(3e4, -176.0), -176.0)

    def test_a_new_sweep_forgets_the_previous_unwrapping(self):
        self._measure_phase(1e4, -178.0)
        self._measure_phase(2e4, 178.0)  # unwrapped to -182
        self.presenter.on_start_requested({})
        self.assertAlmostEqual(self._measure_phase(1e4, 178.0), 178.0)

    def test_end_and_failure_release_the_panel(self):
        self.presenter.present_frequency_sweep_ended(FrequencySweepResultDTO(
            sweep_id="s", role="background", table_height_mm=1.0, status="cancelled", points=(), export_path="C:/x",
        ))
        self.presenter.present_frequency_sweep_failed("hauteur de la table non saisie")
        self.assertEqual(self.running, [False, False])
        self.assertIn("arrêté avant la fin", self.messages[0])
        self.assertTrue(self.messages[1].startswith("Erreur"))

    def test_a_point_related_to_the_reference_is_shown_in_percent(self):
        self.presenter.present_frequency_point_measured(FrequencyPointDTO(
            0, 100.0, 3, (1.0,) * 6, (0.0,) * 6, None,
            relative_to_reference=((0.1, -0.02), None, (-0.005, 0.25)),
        ))
        (view,) = self.points
        self.assertTrue(view.is_relative)
        self.assertEqual(view.in_phase_percent[1], None)  # Y weak in the reference: not plotted
        self.assertAlmostEqual(view.in_phase_percent[0], 10.0)
        self.assertAlmostEqual(view.quadrature_percent[0], -2.0)
        self.assertAlmostEqual(view.in_phase_percent[2], -0.5)
        self.assertAlmostEqual(view.quadrature_percent[2], 25.0)

    def test_a_point_without_reference_keeps_the_raw_plot(self):
        self.presenter.present_frequency_point_measured(
            FrequencyPointDTO(0, 100.0, 3, (3.0, 0.0, 0.0, 4.0, 1.0, 0.0), (0.0,) * 6, None)
        )
        (view,) = self.points
        self.assertFalse(view.is_relative)
        self.assertIsNone(view.in_phase_percent)

    def test_the_end_message_says_why_the_reference_was_not_applied(self):
        self.presenter.present_frequency_sweep_ended(FrequencySweepResultDTO(
            sweep_id="s", role="background", table_height_mm=982.0, status="completed", points=(), export_path="C:/x",
            reference_note="référence non appliquée : mode d'excitation Y_DIR, la référence est en X_DIR",
        ))
        self.assertIn("référence non appliquée : mode", self.messages[-1])

    def test_without_reference_the_text_does_not_ask_for_an_instrument_reference(self):
        views = []
        self.presenter.instrument_reference_changed.connect(views.append)
        self.presenter.present_instrument_reference_state(InstrumentReferenceStateDTO(None, None))
        self.assertNotIn("Référence instrument", views[0].text)
        self.assertIn("jusqu'au bout", views[0].text)

    def test_stop_is_forwarded(self):
        self.presenter.on_stop_requested()
        self.assertEqual(self.service.stops, 1)


if __name__ == "__main__":
    unittest.main()
