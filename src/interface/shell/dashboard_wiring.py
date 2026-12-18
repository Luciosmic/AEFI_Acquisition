"""
Dashboard Wiring

Responsibility:
- Connect Qt signals/slots between the Dashboard's panels (views) and the
  application's presenters. Pure plumbing, no business logic.

Rationale:
- Dashboard itself stays a generic view shell (panels + taskbar) with no
  knowledge of concrete presenters — this module is what couples the two,
  so main.py doesn't have to carry ~190 lines of .connect(...) calls inline.
"""

import logging
from typing import List

from interface.shell.dashboard import Dashboard
from interface.close_request_adapter.close_request_adapter import CloseRequestAdapter
from interface.presenters.closing_guard_presenter import ClosingGuardPresenter
from interface.presenters.mechanical_transmission_presenter import MechanicalTransmissionPresenter
from interface.presenters.motion_presenter import MotionPresenter
from interface.presenters.excitation_presenter import ExcitationPresenter
from interface.presenters.synchronous_detection_presenter import SynchronousDetectionPresenter
from interface.presenters.aefi_continuous_reading_presenter import AefiContinuousReadingPresenter
from interface.presenters.electric_field_probe_presenter import ElectricFieldProbePresenter
from interface.presenters.inertial_probe_presenter import InertialProbePresenter
from interface.presenters.scan_presenter import ScanPresenter
from interface.presenters.hardware_advanced_config_presenter import HardwareAdvancedConfigPresenter
from interface.presenters.sensor_calibration_presenter import SensorCalibrationPresenter
from interface.presenters.source_geometry_calibration_presenter import SourceGeometryCalibrationPresenter
from interface.presenters.hardware_component_presenter import HardwareComponentPresenter
from interface.presenters.frequency_sweep_presenter import FrequencySweepPresenter
from interface.presenters.acquisition_throughput_characterization_presenter import (
    AcquisitionThroughputCharacterizationPresenter,
)
from interface.presenters.adc_output_rate_characterization_presenter import AdcOutputRateCharacterizationPresenter
from interface.presenters.event_log_presenter import EventLogPresenter
from interface.presenters.operator_presenter import OperatorPresenter
from interface.presenters.measured_object_presenter import MeasuredObjectPresenter
from interface.presenters.quadrature_sign_presenter import QuadratureSignPresenter
from interface.shell.fly_line_preview_overlay.fly_line_preview_overlay import wire_fly_line_preview

logger = logging.getLogger(__name__)


def wire_dashboard(
    dashboard: Dashboard,
    motion_presenter: MotionPresenter,
    excitation_presenter: ExcitationPresenter,
    synchronous_detection_presenter: SynchronousDetectionPresenter,
    aefi_continuous_reading_presenter: AefiContinuousReadingPresenter,
    electric_field_probe_presenter: ElectricFieldProbePresenter,
    inertial_probe_presenter: InertialProbePresenter,
    scan_presenter: ScanPresenter,
    hardware_config_presenter: HardwareAdvancedConfigPresenter,
    sensor_calibration_presenter: SensorCalibrationPresenter,
    source_geometry_calibration_presenter: SourceGeometryCalibrationPresenter,
    hardware_component_presenters: List[HardwareComponentPresenter],
    event_log_presenter: EventLogPresenter,
    acquisition_throughput_presenter: AcquisitionThroughputCharacterizationPresenter,
    adc_output_rate_presenter: AdcOutputRateCharacterizationPresenter,
    operator_presenter: OperatorPresenter,
    mechanical_transmission_presenter: MechanicalTransmissionPresenter,
    measured_object_presenter: MeasuredObjectPresenter,
    frequency_sweep_presenter: FrequencySweepPresenter,
    quadrature_sign_presenter: QuadratureSignPresenter,
) -> None:
    """Connect every dashboard panel to its presenter. Called once from
    main.py right after the dashboard and presenters are constructed."""
    print("--- Wiring Presenters to Panels ---")

    # Logs Panel — event audit log size + user-confirmed deletion of old sessions
    logs_panel = dashboard.panels["logs"]
    logs_panel.manage_requested.connect(event_log_presenter.refresh)
    logs_panel.purge_requested.connect(event_log_presenter.on_purge_requested)
    logs_panel.purge_confirmed.connect(event_log_presenter.on_purge_confirmed)
    event_log_presenter.summary_updated.connect(logs_panel.set_event_log_summary)
    event_log_presenter.purge_confirmation_needed.connect(logs_panel.confirm_purge)
    event_log_presenter.refresh()

    # Operator of an acquisition — one registry, one selector per panel that
    # starts an exported acquisition (Scan, Continuous Reading).
    for selector in (
        dashboard.panels["scan_control"].operator_selector,
        dashboard.panels["aefi_continuous_reading"].operator_selector,
        dashboard.panels["frequency_sweep"].operator_selector,
    ):
        selector.register_requested.connect(operator_presenter.on_register_requested)
        operator_presenter.operators_listed.connect(selector.set_operators)
        operator_presenter.operator_registered.connect(selector.on_operator_registered)
        operator_presenter.registration_failed.connect(selector.on_registration_failed)
    operator_presenter.refresh_state()

    # Measured object of an acquisition — one registry, one selector per panel that
    # starts an exported acquisition, and the Objets mesurés panel to manage it.
    wire_measured_objects(
        (
            dashboard.panels["scan_control"].measured_object_selector,
            dashboard.panels["aefi_continuous_reading"].measured_object_selector,
            dashboard.panels["frequency_sweep"].measured_object_selector,
        ),
        dashboard.panels["measured_objects"],
        measured_object_presenter,
    )

    # Frequency sweep — reference / background / object vs excitation frequency
    wire_frequency_sweep(dashboard.panels["frequency_sweep"], frequency_sweep_presenter)

    # Motion Panel
    motion_panel = dashboard.panels["motion"]
    motion_panel.jog_requested.connect(motion_presenter.on_jog_requested)
    motion_panel.move_to_requested.connect(motion_presenter.on_move_to_requested)
    motion_panel.move_both_requested.connect(motion_presenter.on_move_both_requested)
    motion_panel.move_to_increments_requested.connect(motion_presenter.on_move_to_increments_requested)
    motion_panel.move_to_center_requested.connect(motion_presenter.on_move_to_center_requested)
    motion_panel.home_requested.connect(motion_presenter.on_home_requested)
    motion_panel.stop_requested.connect(motion_presenter.on_stop_requested)
    motion_panel.estop_requested.connect(motion_presenter.on_estop_requested)
    motion_panel.speed_mode_changed.connect(motion_presenter.on_speed_mode_requested)

    motion_presenter.position_updated.connect(motion_panel.update_position)
    motion_presenter.increments_updated.connect(motion_panel.update_increments)
    motion_presenter.status_updated.connect(motion_panel.update_status)
    motion_presenter.jog_enabled_changed.connect(motion_panel.set_jog_enabled)
    motion_presenter.limits_updated.connect(motion_panel.set_axis_limits)
    # The scan zone is written in the same referential as the motion panel, and its centre follows the same limits.
    # Connected here, before motion_presenter.initialize() emits the limits.
    motion_presenter.limits_updated.connect(dashboard.panels["scan_control"].set_axis_limits)
    motion_presenter.conversion_banner_changed.connect(motion_panel.set_calibration_banner)

    # Motion Panel -> Scan configuration (referential: limit switches vs. centred, chosen next to the positions)
    motion_panel.referential_changed.connect(dashboard.panels["scan_control"].set_referential_mode)
    motion_panel.jog_increments_requested.connect(motion_presenter.on_jog_increments_requested)

    # Initialize presenter to fetch limits
    motion_presenter.initialize()
    logger.debug("Motion panel wired")

    # Excitation Panel
    excitation_panel = dashboard.panels["excitation"]
    logger.debug("Connecting signal: excitation_panel.excitation_changed -> excitation_presenter.on_excitation_changed")
    excitation_panel.excitation_changed.connect(excitation_presenter.on_excitation_changed)
    excitation_presenter.excitation_updated.connect(excitation_panel.set_state)
    excitation_panel.link_toggled.connect(excitation_presenter.on_link_toggled)
    excitation_presenter.link_state_changed.connect(excitation_panel.set_link_state)
    excitation_presenter.controller_changed.connect(excitation_panel.set_controller)
    excitation_presenter.applied_levels_updated.connect(excitation_panel.set_applied_levels)
    excitation_presenter.refresh_state()
    synchronous_detection_presenter.sphere_phases_updated.connect(excitation_panel.set_synchronous_detection_state)
    excitation_panel.lock_in_detection_toggled.connect(synchronous_detection_presenter.on_lock_in_detection_toggled)
    excitation_panel.compensation_toggle_requested.connect(synchronous_detection_presenter.on_compensation_toggle_requested)
    synchronous_detection_presenter.compensation_state_changed.connect(excitation_panel.set_compensation_state)
    excitation_panel.lock_in_phase_offset_changed.connect(synchronous_detection_presenter.on_lock_in_phase_offset_changed)
    excitation_panel.lock_in_phase_offset_reset_requested.connect(synchronous_detection_presenter.on_lock_in_phase_offset_reset_requested)
    # NOTE: synchronous_detection_presenter.refresh_state() is deliberately
    # NOT called here — compensation_state_changed isn't wired to
    # hardware_config_panel yet at this point (that happens further below,
    # in the Hardware Advanced Config Panel wiring block). Calling it here
    # would emit the real persisted compensation state to no listener, and
    # the panel's toggle button would keep Qt's default (unchecked) instead
    # of the actual persisted state. See the single refresh_state() call
    # after ALL synchronous-detection wiring is complete, below.
    logger.debug("Excitation panel wired")

    # Continuous Acquisition Panel
    aefi_continuous_reading_panel = dashboard.panels["aefi_continuous_reading"]
    aefi_continuous_reading_panel.acquisition_start_requested.connect(aefi_continuous_reading_presenter.on_acquisition_start_requested)
    aefi_continuous_reading_panel.acquisition_stop_requested.connect(aefi_continuous_reading_presenter.on_acquisition_stop_requested)

    # Calibration & Transformation Wiring
    aefi_continuous_reading_panel.calibrate_noise_requested.connect(aefi_continuous_reading_presenter.calibrate_noise)
    aefi_continuous_reading_panel.calibrate_phase_requested.connect(aefi_continuous_reading_presenter.calibrate_phase)
    aefi_continuous_reading_panel.calibrate_primary_requested.connect(aefi_continuous_reading_presenter.calibrate_primary)
    aefi_continuous_reading_panel.reset_calibration_requested.connect(aefi_continuous_reading_presenter.reset_calibration)

    # Correction toggles (panel -> presenter)
    aefi_continuous_reading_panel.noise_toggled.connect(aefi_continuous_reading_presenter.on_noise_toggled)
    aefi_continuous_reading_panel.phase_toggled.connect(aefi_continuous_reading_presenter.on_phase_toggled)
    aefi_continuous_reading_panel.primary_toggled.connect(aefi_continuous_reading_presenter.on_primary_toggled)

    # Correction state feedback (presenter -> panel)
    aefi_continuous_reading_presenter.correction_states_updated.connect(aefi_continuous_reading_panel.update_correction_states)

    aefi_continuous_reading_panel.apply_rotation_toggled.connect(aefi_continuous_reading_presenter.on_rotation_toggled)

    aefi_continuous_reading_presenter.acquisition_started.connect(aefi_continuous_reading_panel.on_acquisition_started)
    aefi_continuous_reading_presenter.acquisition_stopped.connect(aefi_continuous_reading_panel.on_acquisition_stopped)
    aefi_continuous_reading_presenter.acquisition_failed.connect(aefi_continuous_reading_panel.on_acquisition_failed)
    aefi_continuous_reading_presenter.acquisition_control_changed.connect(
        aefi_continuous_reading_panel.set_acquisition_controller
    )
    aefi_continuous_reading_presenter.sample_acquired.connect(aefi_continuous_reading_panel.on_sample_acquired)
    aefi_continuous_reading_presenter.angles_updated.connect(aefi_continuous_reading_panel.update_angles_display)
    logger.debug("Continuous acquisition panel wired")

    # Electric Field Probe Panel
    electric_field_probe_panel = dashboard.panels["electric_field_probe"]
    electric_field_probe_panel.connect_requested.connect(electric_field_probe_presenter.on_connect_requested)
    electric_field_probe_panel.disconnect_requested.connect(electric_field_probe_presenter.on_disconnect_requested)
    electric_field_probe_panel.refresh_battery_requested.connect(electric_field_probe_presenter.on_refresh_battery_requested)
    electric_field_probe_panel.acquisition_start_requested.connect(electric_field_probe_presenter.on_acquisition_start_requested)
    electric_field_probe_panel.acquisition_stop_requested.connect(electric_field_probe_presenter.on_acquisition_stop_requested)
    electric_field_probe_panel.calibrate_noise_requested.connect(electric_field_probe_presenter.calibrate_noise)
    electric_field_probe_panel.reset_calibration_requested.connect(electric_field_probe_presenter.reset_calibration)
    electric_field_probe_panel.noise_toggled.connect(electric_field_probe_presenter.on_noise_toggled)

    electric_field_probe_presenter.probe_connection_changed.connect(electric_field_probe_panel.on_probe_connection_changed)
    electric_field_probe_presenter.probe_axes_defined.connect(electric_field_probe_panel.on_probe_axes_defined)
    electric_field_probe_presenter.acquisition_started.connect(electric_field_probe_panel.on_acquisition_started)
    electric_field_probe_presenter.acquisition_stopped.connect(electric_field_probe_panel.on_acquisition_stopped)
    electric_field_probe_presenter.sample_acquired.connect(electric_field_probe_panel.on_sample_acquired)
    electric_field_probe_presenter.noise_state_updated.connect(electric_field_probe_panel.update_correction_states)
    electric_field_probe_presenter.frequency_correction_changed.connect(electric_field_probe_panel.on_frequency_correction_changed)
    logger.debug("Electric field probe panel wired")

    # Inertial Probe Panel — connection and start are operator actions only.
    inertial_probe_panel = dashboard.panels["inertial_probe"]
    inertial_probe_panel.connect_requested.connect(inertial_probe_presenter.on_connect_requested)
    inertial_probe_panel.disconnect_requested.connect(inertial_probe_presenter.on_disconnect_requested)
    inertial_probe_panel.start_requested.connect(inertial_probe_presenter.on_start_requested)
    inertial_probe_panel.stop_requested.connect(inertial_probe_presenter.on_stop_requested)

    inertial_probe_presenter.connection_changed.connect(inertial_probe_panel.on_connection_changed)
    inertial_probe_presenter.acquisition_started.connect(inertial_probe_panel.on_acquisition_started)
    inertial_probe_presenter.acquisition_stopped.connect(inertial_probe_panel.on_acquisition_stopped)
    inertial_probe_presenter.acquisition_failed.connect(inertial_probe_panel.on_acquisition_failed)
    inertial_probe_presenter.reading_updated.connect(inertial_probe_panel.on_reading_updated)
    logger.debug("Inertial probe panel wired")

    # Two docks, two contexts: "Configuration du banc" holds the component catalog and its
    # mountings (test_bench_configuration); "Calibration et caractérisation" holds the calibrations and the
    # characterization measurements (test_bench_calibration), whose values prefill the catalog forms.
    bench_configuration_panel = dashboard.panels["bench_configuration"]
    calibration_panel = dashboard.panels["calibration"]

    calibration_panel.sensor_calibration_panel.save_calibration_requested.connect(
        sensor_calibration_presenter.on_save_calibration_requested
    )
    calibration_panel.sensor_calibration_panel.trial_rotation_requested.connect(
        sensor_calibration_presenter.on_trial_rotation_requested
    )
    calibration_panel.sensor_calibration_panel.reset_to_default_requested.connect(
        sensor_calibration_presenter.on_reset_to_default_requested
    )
    calibration_panel.sensor_calibration_panel.automatic_calibration_requested.connect(
        sensor_calibration_presenter.on_automatic_calibration_requested
    )
    sensor_calibration_presenter.automatic_calibration_running.connect(
        calibration_panel.sensor_calibration_panel.set_automatic_calibration_running
    )
    sensor_calibration_presenter.status_message.connect(calibration_panel.sensor_calibration_panel.set_status_message)
    sensor_calibration_presenter.latest_calibration_updated.connect(
        calibration_panel.sensor_calibration_panel.on_latest_calibration_updated
    )
    sensor_calibration_presenter.active_rotation_updated.connect(
        calibration_panel.sensor_calibration_panel.on_active_rotation_updated
    )
    sensor_calibration_presenter.refresh_state()

    calibration_panel.source_geometry_panel.save_calibration_requested.connect(
        source_geometry_calibration_presenter.on_save_calibration_requested
    )
    source_geometry_calibration_presenter.latest_calibration_updated.connect(
        calibration_panel.source_geometry_panel.on_latest_calibration_updated
    )
    calibration_panel.source_geometry_panel.measurements_edited.connect(
        source_geometry_calibration_presenter.on_measurements_edited
    )
    source_geometry_calibration_presenter.source_frame_preview_updated.connect(
        calibration_panel.source_geometry_panel.on_source_frame_preview_updated
    )
    source_geometry_calibration_presenter.source_frame_preview_rejected.connect(
        calibration_panel.source_geometry_panel.on_source_frame_preview_rejected
    )
    source_geometry_calibration_presenter.refresh_state()

    # One tab per hardware component kind (boards, signal generation chip, ADC, microcontroller, motors)
    for presenter in hardware_component_presenters:
        component_panel = bench_configuration_panel.add_hardware_component_tab(presenter.kind)
        component_panel.save_requested.connect(presenter.on_save_requested)
        component_panel.mount_requested.connect(presenter.on_mount_requested)
        presenter.components_listed.connect(component_panel.on_components_listed)
        presenter.mounted_component_updated.connect(component_panel.on_mounted_component_updated)
        presenter.status_message.connect(component_panel.set_status_message)
        presenter.refresh_state()

    # Mechanical transmission (µm per increment, driver setting): current value + recording
    transmission_panel = calibration_panel.mechanical_transmission_panel
    transmission_panel.save_requested.connect(mechanical_transmission_presenter.on_save_requested)
    mechanical_transmission_presenter.transmission_changed.connect(transmission_panel.show_transmission)
    mechanical_transmission_presenter.status_message.connect(transmission_panel.set_status_message)
    mechanical_transmission_presenter.scan_running_changed.connect(transmission_panel.set_scan_running)
    mechanical_transmission_presenter.refresh_state()

    # Throughput / noise vs n_avg measurement (Calibration), prefilling the microcontroller form (Configuration)
    throughput_widget = calibration_panel.acquisition_throughput_widget
    # Qt parent keeps the presenter alive: it and its service only reference each other, so
    # without it the garbage collector deletes it and the button silently does nothing (2026-12-01).
    acquisition_throughput_presenter.setParent(throughput_widget)
    throughput_widget.start_requested.connect(acquisition_throughput_presenter.on_start_requested)
    acquisition_throughput_presenter.running_changed.connect(throughput_widget.set_running)
    acquisition_throughput_presenter.status_message.connect(throughput_widget.set_status_message)
    acquisition_throughput_presenter.point_measured.connect(throughput_widget.add_point)
    acquisition_throughput_presenter.characterization_succeeded.connect(throughput_widget.show_result)
    microcontroller_panel = bench_configuration_panel.hardware_component_panels.get("microcontroller")
    if microcontroller_panel is not None:
        acquisition_throughput_presenter.component_values_measured.connect(microcontroller_panel.prefill_values)
    acquisition_throughput_presenter.request_defaults.connect(throughput_widget.set_request_defaults)
    acquisition_throughput_presenter.refresh_state()

    # ADC output data rate measured on DRDY (Calibration), prefilling the ADC form (Configuration)
    odr_widget = calibration_panel.adc_output_rate_widget
    adc_output_rate_presenter.setParent(odr_widget)  # same reason as the throughput presenter above
    odr_widget.start_requested.connect(adc_output_rate_presenter.on_start_requested)
    adc_output_rate_presenter.running_changed.connect(odr_widget.set_running)
    adc_output_rate_presenter.status_message.connect(odr_widget.set_status_message)
    adc_output_rate_presenter.point_measured.connect(odr_widget.add_point)
    adc_output_rate_presenter.characterization_succeeded.connect(odr_widget.show_result)
    adc_output_rate_presenter.request_defaults.connect(odr_widget.set_request_defaults)
    adc_panel = bench_configuration_panel.hardware_component_panels.get("adc")
    if adc_panel is not None:
        adc_output_rate_presenter.component_values_measured.connect(adc_panel.prefill_values)
    adc_output_rate_presenter.refresh_state()
    logger.debug("Calibration panel wired")

    # Scan Panels Wiring
    scan_control_panel = dashboard.panels["scan_control"]
    # Same data, two views: heatmaps and profiles
    aefi_voltage_panels = (dashboard.panels["aefi_voltage_map"], dashboard.panels["aefi_voltage_profiles"])
    electric_field_panels = (dashboard.panels["electric_field_map"], dashboard.panels["electric_field_profiles"])

    # Control -> Presenter
    scan_control_panel.scan_start_requested.connect(scan_presenter.on_scan_start_requested)
    scan_control_panel.scan_stop_requested.connect(scan_presenter.on_scan_stop_requested)
    scan_control_panel.scan_pause_requested.connect(scan_presenter.on_scan_pause_requested)
    scan_control_panel.scan_resume_requested.connect(scan_presenter.on_scan_resume_requested)

    # Presenter -> Control
    scan_presenter.status_updated.connect(scan_control_panel.update_status)
    scan_presenter.start_availability_changed.connect(scan_control_panel.set_start_availability)
    scan_presenter.refresh_start_availability()
    # Quadrature not corrected (no sign declared on the mounted conditioning board): a warning, START allowed.
    quadrature_sign_presenter.warning_changed.connect(scan_control_panel.set_quadrature_sign_warning)
    quadrature_sign_presenter.refresh()
    scan_presenter.scan_started.connect(lambda scan_id, _: scan_control_panel.on_scan_started(scan_id))
    scan_presenter.scan_completed.connect(scan_control_panel.on_scan_completed)
    scan_presenter.scan_failed.connect(scan_control_panel.on_scan_failed)
    scan_presenter.scan_cancelled.connect(scan_control_panel.on_scan_cancelled)
    scan_presenter.scan_paused.connect(scan_control_panel.on_scan_paused)
    scan_presenter.scan_resumed.connect(scan_control_panel.on_scan_resumed)

    # Presenter -> Visualization
    def on_scan_started_viz(scan_id, config):
        if config.get("scan_kind") == "line":
            init = "initialize_line"
            geometry = (
                config["start_x"], config["start_y"],
                config["end_x"], config["end_y"], config["n_points"],
            )
        else:
            init = "initialize_scan"
            geometry = (
                config["x_min"], config["x_max"], config["x_nb_points"],
                config["y_min"], config["y_max"], config["y_nb_points"],
            )
        for panel in aefi_voltage_panels + electric_field_panels:
            # Instrument reference subtracted: the useful_* channels first (shown by default), raw ones after.
            channels = None
            if config.get("useful_signal") and panel in aefi_voltage_panels:
                channels = tuple("useful_" + c for c in panel.VOLTAGE_CHANNELS) + tuple(panel.VOLTAGE_CHANNELS)
            getattr(panel, init)(*geometry, channels=channels)

    def on_scan_progress_viz(current, total, data):
        # data has 'x', 'y', 'value'. Deferred redraw: a panel redraws on its
        # own timer (and not while hidden), never once per point.
        for panel in aefi_voltage_panels:
            panel.update_data_point_from_position(data["x"], data["y"], data["value"], redraw=False)

    def on_field_scan_progress_viz(current, total, data):
        for panel in electric_field_panels:
            panel.update_data_point_from_position(data["x"], data["y"], data["value"], redraw=False)

    scan_presenter.scan_started.connect(on_scan_started_viz)
    scan_presenter.scan_progress.connect(on_scan_progress_viz)
    # Provisional points of a fly line being swept: drawn, then erased if the line is not
    # confirmed (abandoned, scan cancelled or failed).
    wire_fly_line_preview(scan_presenter, aefi_voltage_panels)
    scan_presenter.field_scan_progress.connect(on_field_scan_progress_viz)
    logger.debug("Scan panels wired")

    # Hardware Advanced Config Panel Wiring
    hardware_config_panel = dashboard.panels["hardware_config"]

    # Presenter -> Panel
    hardware_config_presenter.hardware_list_updated.connect(hardware_config_panel.set_hardware_list)
    hardware_config_presenter.specs_loaded.connect(hardware_config_panel.set_parameter_specs)
    hardware_config_presenter.controller_changed.connect(hardware_config_panel.set_controller)
    hardware_config_presenter.status_message.connect(hardware_config_panel.set_status_message)
    hardware_config_presenter.config_applied.connect(lambda hw_id: hardware_config_panel.set_status_message(f"Configuration applied to {hw_id}"))

    # Panel -> Presenter
    hardware_config_panel.hardware_selected.connect(hardware_config_presenter.select_hardware)
    hardware_config_panel.apply_requested.connect(hardware_config_presenter.apply_configuration)
    hardware_config_panel.save_default_requested.connect(hardware_config_presenter.save_configuration_as_default)
    hardware_config_panel.reset_default_requested.connect(hardware_config_presenter.reset_configuration_to_default)

    # Synchronous Detection (calibration point + compensation toggle) — Panel -> Presenter
    hardware_config_panel.save_calibration_point_requested.connect(
        synchronous_detection_presenter.on_save_calibration_point_requested
    )
    hardware_config_panel.compensation_toggle_requested.connect(
        synchronous_detection_presenter.on_compensation_toggle_requested
    )
    # Synchronous Detection — Presenter -> Panel
    synchronous_detection_presenter.compensation_state_changed.connect(
        hardware_config_panel.set_compensation_enabled_state
    )
    synchronous_detection_presenter.status_message.connect(hardware_config_panel.set_status_message)

    # All synchronous-detection wiring (both panels, both directions) is now
    # complete — safe to push the real persisted state (sphere phases +
    # compensation-enabled) to both panels for the first time.
    synchronous_detection_presenter.refresh_state()

    # Initialize: refresh hardware list on startup
    hardware_config_presenter.refresh_hardware_list()

    logger.debug("Hardware config panel wired")

    logger.debug("Transformation panel wired (via constructor)")


def wire_measured_objects(selectors, registry_panel, presenter: MeasuredObjectPresenter) -> None:
    """Every measured object selector and the Objets mesurés panel follow one registry.
    The panel keeps the presenter alive (Qt parent): Qt connections do not, and the
    presenter, its service and its bus only reference each other (see wire_frequency_sweep)."""
    presenter.setParent(registry_panel)
    for selector in selectors:
        selector.register_requested.connect(presenter.on_register_requested)
        presenter.measured_objects_listed.connect(selector.set_measured_objects)
        presenter.measured_object_registered.connect(selector.on_measured_object_registered)
        presenter.registration_failed.connect(selector.on_registration_failed)

    registry_panel.register_requested.connect(presenter.on_register_requested)
    registry_panel.rename_requested.connect(presenter.on_rename_requested)
    registry_panel.delete_requested.connect(presenter.on_delete_requested)
    presenter.measured_objects_listed.connect(registry_panel.set_measured_objects)
    presenter.measured_object_registered.connect(registry_panel.on_measured_object_registered)
    presenter.registration_failed.connect(registry_panel.show_failure)
    presenter.management_done.connect(registry_panel.show_done)
    presenter.management_failed.connect(registry_panel.show_failure)
    presenter.refresh_state()


def wire_frequency_sweep(panel, presenter: FrequencySweepPresenter) -> None:
    """Connect the Frequency Sweep panel to its presenter, and keep the
    presenter alive. Nothing else references it once main's composition
    returns (its service only references it back): without a Qt parent, the
    garbage collector deletes it and the Start button silently does nothing
    (seen at the bench on 2026-11-12)."""
    presenter.setParent(panel)
    panel.start_requested.connect(presenter.on_start_requested)
    panel.stop_requested.connect(presenter.on_stop_requested)
    presenter.request_defaults.connect(panel.set_request_defaults)
    presenter.running_changed.connect(panel.set_running)
    presenter.status_message.connect(panel.set_status_message)
    presenter.point_measured.connect(panel.add_point)
    panel.use_reference_requested.connect(presenter.on_use_reference_requested)
    panel.stop_reference_requested.connect(presenter.on_stop_reference_requested)
    presenter.instrument_reference_changed.connect(panel.set_instrument_reference)
    presenter.refresh_state()


def wire_closing_guard(app, dashboard: Dashboard, adapter: CloseRequestAdapter, presenter: ClosingGuardPresenter) -> None:
    """Both ways the application closes go through the closing guard: the main window (cross, Alt+F4,
    taskbar) and the system's session end request. The dashboard keeps the adapter alive (it holds its
    close handler) and the presenter (Qt parent): nothing else references them once main's composition returns."""
    presenter.setParent(dashboard)
    presenter.close_refused.connect(dashboard.show_close_refused)
    dashboard.set_close_request_handler(adapter.on_window_close)
    app.commitDataRequest.connect(adapter.on_session_end_request)
    logger.info("Closing guard wired: main window close and session end request.")
