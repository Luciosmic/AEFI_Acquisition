"""
Excitation Configuration Presenter - Interface V2

Bridges between ExcitationConfigurationService and ExcitationPanel.
Adapted from interface v1 for PySide6.
"""

import logging

from PySide6.QtCore import QObject, Signal, Slot
from application.shared.excitation_configuration_service.excitation_configuration_service import (
    ExcitationConfigurationService,
    EXCITATION_FREQUENCY_CHANGED_TOPIC,
    DDS_CHANNEL_CONFIG_CHANGED_TOPIC,
    EXCITATION_DDS_LINK_CHANGED_TOPIC,
    EXCITATION_CONTROL_CHANGED_TOPIC,
)
from domain.shared_kernel.excitation.value_objects.excitation_mode import ExcitationMode
from domain.shared_kernel.excitation.value_objects.excitation_parameters import ExcitationParameters
from domain.shared_kernel.events.i_domain_event_bus.i_domain_event_bus import IDomainEventBus


logger = logging.getLogger(__name__)


class ExcitationPresenter(QObject):
    """
    Presenter for the Excitation Configuration Panel.
    - Receives UI events and calls Service
    - Emits signals for UI updates
    """

    # Signals emitted to the UI
    excitation_updated = Signal(str, float, float, float)  # mode_name, level_s1_s2_percent, level_s3_s4_percent, frequency
    excitation_error = Signal(str)  # error_message
    link_state_changed = Signal(bool)  # linked
    controller_changed = Signal(str)  # who drives the excitation ("" = free, settable by hand)
    # Level the DDS really applies, per sphere pair, as display text (S1-S2, S3-S4):
    # the AD9106 rounds the gain code down to a multiple of 16 (20 % -> 19.83 %).
    applied_levels_updated = Signal(str, str)

    def __init__(self, service: ExcitationConfigurationService, event_bus: IDomainEventBus):
        super().__init__()
        self._service = service
        # The Hardware Config tab can change frequency, or channel 1/2
        # gain/phase, directly on the shared DDS — refresh this panel's
        # display when that happens instead of going stale. The service
        # itself (subscribed before this presenter — see main.py
        # construction order) has already recomputed mode/level by the time
        # this handler runs.
        event_bus.subscribe(EXCITATION_FREQUENCY_CHANGED_TOPIC, self._on_hardware_config_changed)
        event_bus.subscribe(DDS_CHANNEL_CONFIG_CHANGED_TOPIC, self._on_hardware_config_changed)
        event_bus.subscribe(EXCITATION_DDS_LINK_CHANGED_TOPIC, self._on_link_changed)
        # A controller (scan, automatic calibration) drives the excitation:
        # its changes must show up here, and the panel is locked meanwhile.
        event_bus.subscribe(EXCITATION_CONTROL_CHANGED_TOPIC, self._on_control_changed)

    def _on_hardware_config_changed(self, event) -> None:
        self.refresh_state()

    def _on_control_changed(self, event) -> None:
        self.refresh_state()  # pushes the controller too

    def _on_link_changed(self, event) -> None:
        self.link_state_changed.emit(self._service.is_linked())

    def refresh_state(self) -> None:
        """Push the service's current parameters to the UI (startup + external changes)."""
        params = self._service.get_current_parameters()
        self.excitation_updated.emit(
            params.mode.name, params.level_s1_s2.value, params.level_s3_s4.value, params.frequency
        )
        self.link_state_changed.emit(self._service.is_linked())
        self.controller_changed.emit(self._service.get_controller() or "")
        self._emit_applied_levels()

    @Slot(bool)
    def on_link_toggled(self, linked: bool) -> None:
        """Handle the Excitation panel's own "Link" checkbox being toggled by the user."""
        result = self._service.set_link(linked)
        if result.is_failure:
            self.excitation_error.emit(f"Lien non modifié : {result.error}")
            self.link_state_changed.emit(self._service.is_linked())

    @Slot(str, float, float, float)
    def on_excitation_changed(
        self, mode_code: str, level_s1_s2_percent: float, level_s3_s4_percent: float, frequency: float
    ):
        """
        Handle excitation change from panel.

        Args:
            mode_code: Mode code string (X_DIR, Y_DIR, CIRCULAR_PLUS, etc.)
            level_s1_s2_percent: Level of spheres S1/S2, DDS2 generator (0.0 - 100.0)
            level_s3_s4_percent: Level of spheres S3/S4, DDS1 generator (0.0 - 100.0)
            frequency: Frequency in Hz
        """
        try:
            # Convert mode code to ExcitationMode enum
            mode = self._code_to_mode(mode_code)

            # Call service
            result = self._service.set_excitation(mode, level_s1_s2_percent, level_s3_s4_percent, frequency)
            if result.is_failure:
                self.excitation_error.emit(f"Excitation non modifiée : {result.error}")
                self.refresh_state()  # put the panel back on the real excitation
                return

            # Emit signal for UI confirmation
            self.excitation_updated.emit(mode_code, level_s1_s2_percent, level_s3_s4_percent, frequency)
            self._emit_applied_levels()

        except Exception as e:
            error_msg = f"Failed to set excitation: {str(e)}"
            logger.error(error_msg)
            self.excitation_error.emit(error_msg)

    @staticmethod
    def format_applied_level(level_percent: float, gain_code: int) -> str:
        """Display text of an applied level: 'applied 19.83 % (DDS code 1088)'."""
        return f"applied {level_percent:.2f} % (DDS code {gain_code})"

    def _emit_applied_levels(self) -> None:
        applied = self._service.get_applied_excitation()
        self.applied_levels_updated.emit(
            self.format_applied_level(applied.level_s1_s2_percent, applied.gain_code_s1_s2),
            self.format_applied_level(applied.level_s3_s4_percent, applied.gain_code_s3_s4),
        )

    def get_current_parameters(self) -> ExcitationParameters:
        """Get current excitation parameters from service."""
        return self._service.get_current_parameters()

    def _code_to_mode(self, code: str) -> ExcitationMode:
        """Convert mode code string to ExcitationMode enum."""
        mapping = {
            "X_DIR": ExcitationMode.X_DIR,
            "Y_DIR": ExcitationMode.Y_DIR,
            "CIRCULAR_PLUS": ExcitationMode.CIRCULAR_PLUS,
            "CIRCULAR_MINUS": ExcitationMode.CIRCULAR_MINUS,
            "CUSTOM": ExcitationMode.CUSTOM
        }
        return mapping.get(code, ExcitationMode.X_DIR)
