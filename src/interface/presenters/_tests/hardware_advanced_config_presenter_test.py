"""
Unit tests for HardwareAdvancedConfigPresenter's frequency sync with the
Excitation panel (see hardware_advanced_config_presenter.py docstring).
"""

import unittest

from domain.test_bench_configuration.value_objects.hardware_component_kind.hardware_component_kind import (
    HardwareComponentKind,
)

from interface.presenters.hardware_advanced_config_presenter import HardwareAdvancedConfigPresenter
from infrastructure.in_memory_event_bus.in_memory_event_bus import InMemoryEventBus
from application.shared.hardware_configuration_service.hardware_configuration_service import (
    HardwareConfigurationService,
)
from application.shared.excitation_configuration_service.excitation_configuration_service import (
    EXCITATION_FREQUENCY_CHANGED_TOPIC,
)
from domain.shared_kernel.events.excitation_frequency_changed.excitation_frequency_changed import (
    ExcitationFrequencyChanged,
)
from domain.shared_kernel.events.dds_channel_config_changed.dds_channel_config_changed import (
    DdsChannelConfigChanged,
)
from domain.shared_kernel.events.excitation_dds_link_changed.excitation_dds_link_changed import (
    ExcitationDdsLinkChanged,
)
from interface.presenters.hardware_advanced_config_presenter import (
    DDS_CHANNEL_CONFIG_CHANGED_TOPIC,
    EXCITATION_DDS_LINK_CHANGED_TOPIC,
)
from domain.shared_kernel.value_objects.hardware_configuration.hardware_advanced_parameter_schema import (
    NumberParameterSchema,
    BooleanParameterSchema,
)


class FakeAD9106Configurator:
    """Duck-typed IHardwareAdvancedConfigurator — no hardware, no disk I/O."""

    hardware_id = "ad9106_dds"
    display_name = "AD9106 DDS"
    bench_place = HardwareComponentKind.SIGNAL_GENERATION_CHIP

    @staticmethod
    def get_parameter_specs():
        return [
            NumberParameterSchema(
                key="frequency_hz", display_name="Frequency", default_value=1000.0,
                min_value=0.1, max_value=8_000_000.0, unit="Hz", group="Global",
            ),
            NumberParameterSchema(
                key="ch1_gain", display_name="DDS 1 Gain", default_value=0.0,
                min_value=0.0, max_value=16376.0, group="DDS 1",
            ),
            NumberParameterSchema(
                key="ch1_phase", display_name="DDS 1 Phase", default_value=0.0,
                min_value=0.0, max_value=65535.0, group="DDS 1",
            ),
            NumberParameterSchema(
                key="ch2_gain", display_name="DDS 2 Gain", default_value=0.0,
                min_value=0.0, max_value=16376.0, group="DDS 2",
            ),
            NumberParameterSchema(
                key="ch2_phase", display_name="DDS 2 Phase", default_value=0.0,
                min_value=0.0, max_value=65535.0, group="DDS 2",
            ),
            BooleanParameterSchema(
                key="link_dds1_dds2", display_name="Link DDS1-DDS2", default_value=True, group="Global",
            ),
        ]

    def __init__(self):
        self.reset_called = False

    def apply_config(self, config):
        pass

    def save_config_as_default(self, config):
        pass

    def reset_to_default(self):
        self.reset_called = True


class TestHardwareAdvancedConfigPresenterFrequencySync(unittest.TestCase):
    def setUp(self):
        self.event_bus = InMemoryEventBus()
        self.service = HardwareConfigurationService([FakeAD9106Configurator()])
        self.presenter = HardwareAdvancedConfigPresenter(self.service, self.event_bus)
        self.received = []
        self.presenter.specs_loaded.connect(lambda hw_id, specs: self.received.append((hw_id, specs)))

    def test_excitation_panel_frequency_change_refreshes_selected_ad9106_specs(self):
        self.presenter.select_hardware("ad9106_dds")
        self.received.clear()  # drop the select_hardware() emission itself

        self.event_bus.publish(
            EXCITATION_FREQUENCY_CHANGED_TOPIC, ExcitationFrequencyChanged(frequency_hz=2500.0)
        )

        self.assertEqual(len(self.received), 1)
        hw_id, specs = self.received[0]
        self.assertEqual(hw_id, "ad9106_dds")
        freq_spec = next(s for s in specs if s.key == "frequency_hz")
        self.assertEqual(freq_spec.default_value, 2500.0)
        # Other specs must survive untouched — a full re-fetch would revert
        # any unsaved edit and also re-read the (possibly stale) default file.
        gain_spec = next(s for s in specs if s.key == "ch1_gain")
        self.assertEqual(gain_spec.default_value, 0.0)

    def test_selecting_hardware_names_its_bench_place(self):
        messages = []
        self.presenter.status_message.connect(messages.append)

        self.presenter.select_hardware("ad9106_dds")

        self.assertEqual(
            messages[-1], "Loaded configuration for AD9106 DDS — place du banc : Génération des signaux d'excitation"
        )

    def test_frequency_change_ignored_when_no_hardware_selected(self):
        self.event_bus.publish(
            EXCITATION_FREQUENCY_CHANGED_TOPIC, ExcitationFrequencyChanged(frequency_hz=2500.0)
        )
        self.assertEqual(self.received, [])

    def test_excitation_panel_level_change_refreshes_gain_and_phase_for_that_channel(self):
        self.presenter.select_hardware("ad9106_dds")
        self.received.clear()

        self.event_bus.publish(
            DDS_CHANNEL_CONFIG_CHANGED_TOPIC, DdsChannelConfigChanged(channel=2, gain=1650, phase=32768)
        )

        self.assertEqual(len(self.received), 1)
        hw_id, specs = self.received[0]
        self.assertEqual(hw_id, "ad9106_dds")
        by_key = {s.key: s.default_value for s in specs}
        self.assertEqual(by_key["ch2_gain"], 1650)
        self.assertEqual(by_key["ch2_phase"], 32768)
        # Channel 1 and frequency must be untouched.
        self.assertEqual(by_key["ch1_gain"], 0.0)
        self.assertEqual(by_key["ch1_phase"], 0.0)
        self.assertEqual(by_key["frequency_hz"], 1000.0)

    def test_dds_channel_change_ignored_when_no_hardware_selected(self):
        self.event_bus.publish(
            DDS_CHANNEL_CONFIG_CHANGED_TOPIC, DdsChannelConfigChanged(channel=1, gain=100, phase=0)
        )
        self.assertEqual(self.received, [])

    def test_reset_configuration_to_default_calls_provider_and_refreshes_specs(self):
        self.presenter.select_hardware("ad9106_dds")
        fake_provider = self.service._providers_by_id["ad9106_dds"]
        self.received.clear()

        self.presenter.reset_configuration_to_default()

        self.assertTrue(fake_provider.reset_called)
        self.assertEqual(len(self.received), 1)
        hw_id, specs = self.received[0]
        self.assertEqual(hw_id, "ad9106_dds")
        self.assertGreaterEqual(len(specs), 1)

    def test_reset_configuration_to_default_without_selection_emits_error(self):
        messages = []
        self.presenter.status_message.connect(messages.append)

        self.presenter.reset_configuration_to_default()

        self.assertEqual(self.received, [])
        self.assertTrue(any("No hardware selected" in m for m in messages))

    def test_excitation_panel_link_toggle_refreshes_link_spec(self):
        self.presenter.select_hardware("ad9106_dds")
        self.received.clear()

        self.event_bus.publish(EXCITATION_DDS_LINK_CHANGED_TOPIC, ExcitationDdsLinkChanged(linked=False))

        self.assertEqual(len(self.received), 1)
        hw_id, specs = self.received[0]
        self.assertEqual(hw_id, "ad9106_dds")
        link_spec = next(s for s in specs if s.key == "link_dds1_dds2")
        self.assertFalse(link_spec.default_value)


class TestHardwareAdvancedConfigPresenterControl(unittest.TestCase):
    """While a use case holds the selected hardware's configuration, the panel
    shows who and every change by hand is refused."""

    def setUp(self):
        self.event_bus = InMemoryEventBus()
        self.service = HardwareConfigurationService([FakeAD9106Configurator()], self.event_bus)
        self.presenter = HardwareAdvancedConfigPresenter(self.service, self.event_bus)
        self.controllers, self.messages = [], []
        self.presenter.controller_changed.connect(self.controllers.append)
        self.presenter.status_message.connect(self.messages.append)
        self.presenter.select_hardware("ad9106_dds")

    def test_selection_then_take_and_release_are_shown(self):
        self.service.take_control("ad9106_dds", "caractérisation")
        self.service.release_control("ad9106_dds", "caractérisation")
        # select (free), taken, released -> reselect (free)
        self.assertEqual(self.controllers, ["", "caractérisation", ""])

    def test_reset_by_hand_is_refused_with_a_message(self):
        self.service.take_control("ad9106_dds", "caractérisation")
        self.presenter.reset_configuration_to_default()
        self.assertIn("caractérisation", self.messages[-1])
        self.assertTrue(self.messages[-1].startswith("Error"))


if __name__ == "__main__":
    unittest.main()
