"""Le presenter des Acquisitions avec une vue Fake, le vrai catalogue et le vrai service de traitement sur des Fakes."""

import logging

import pytest

from ....application.acquisition_catalog_service.acquisition_catalog_service import AcquisitionCatalogService
from ....application.post_processing_service.dtos.scan_samples_dto import ScanSamplesDTO
from ....application.post_processing_service.post_processing_service import PostProcessingService
from ....domain.acquisition_record.acquisition_record import AcquisitionRecord
from ....domain.acquisition_record.repositories.i_acquisition_repository import IAcquisitionRepository
from ....domain.processing._tests.synthetic_scan_generator import SyntheticScanGenerator
from ....domain.processing.processing_steps.processing_steps import LINE_COMPENSATED, STEP_NAMES, ProcessingParameters
from ....infrastructure.csv_scan_reader.fake.fake_csv_scan_reader import FakeCsvScanReader
from ....infrastructure.hdf5_step_writer.fake.fake_hdf5_step_writer import FakeHdf5StepWriter
from ..acquisitions_presenter import AcquisitionsPresenter

EXPORT = "/export"
OK, OTHER, BROKEN, DONE = "20261112_stepScan_ok", "20261113_flyScan_other", "20261114_stepScan_broken", "20261115_flyScan_done"


class _Signal:
    def __init__(self):
        self._slots = []

    def connect(self, slot):
        self._slots.append(slot)

    def emit(self, *args):
        for slot in self._slots:
            slot(*args)


class FakeAcquisitionsView:
    def __init__(self):
        self.selection_changed = _Signal()
        self.process_selection_requested = _Signal()
        self.process_pending_requested = _Signal()
        self.open_folder_requested = _Signal()
        self.rows = []
        self.opened_folders = []

    def set_rows(self, rows):
        self.rows = list(rows)

    def select(self, name):
        """As the real panel: selecting a row reports the selection."""
        self.selected = name
        self.selection_changed.emit([name])

    def open_folder(self, path):
        self.opened_folders.append(path)

    def row(self, name):
        return next(row for row in self.rows if row.name == name)


class _Export(IAcquisitionRepository):
    """An export held in memory: processing an acquisition stores its steps file, as the real one does on disk."""

    def __init__(self, names_with_steps):
        self.steps_stored = {name: (name in names_with_steps) for name in (OK, OTHER, BROKEN, DONE)}
        self.rotations = {}  # name -> AppliedRotation the parameters file of that acquisition gives
        self.rotation_problems = {}  # name -> why the file's rotation cannot be used

    def list_acquisitions(self, export_folder):
        records = []
        for name, kind in sorted((n, "flyScan" if "flyScan" in n else "stepScan") for n in self.steps_stored):
            stored = self.steps_stored[name]
            folder = f"{EXPORT}/{name}"
            records.append(AcquisitionRecord(
                name=name, kind=kind, folder=folder, csv_file=f"{folder}/{name}_aefi.csv",
                acquisition_file=f"{folder}/{name}.h5", csv_modified_at=100.0,
                steps_modified_at=200.0 if stored else None, steps_hold_preprocessed=stored,
                applied_rotation=self.rotations.get(name), rotation_problem=self.rotation_problems.get(name),
            ))
        return records


class _Writer(FakeHdf5StepWriter):
    def __init__(self, export, name):
        super().__init__()
        self._export, self._name = export, name

    def close(self):
        super().close()
        if "preprocessed" in {s.split(" @")[0] for s in self.processing_history()}:
            self._export.steps_stored[self._name] = True


class _RecordingService(PostProcessingService):
    """The real service, which also keeps the request it was given."""

    def __init__(self, reader, writer, requests):
        super().__init__(reader, writer)
        self._requests = requests

    def process_scan(self, request):
        self._requests.append(request)
        return super().process_scan(request)


class _Parts:
    """The presenter wired to fakes; `writers` keeps the writer made for each acquisition, `calls` the files processed."""

    def __init__(self, names_with_steps=(DONE,), rotation_angles=(0.0, 0.0, 45.0)):
        generator = SyntheticScanGenerator(grid_size=12, scan_range=10.0)
        data = generator.generate_base_signal()
        channels = ('voltage_x_in_phase', 'voltage_x_quadrature', 'voltage_y_in_phase',
                    'voltage_y_quadrature', 'voltage_z_in_phase', 'voltage_z_quadrature')
        samples = ScanSamplesDTO(x=generator.X.ravel(), y=generator.Y.ravel(), values=data.reshape(-1, 6), channel_names=channels)
        self.reader = FakeCsvScanReader()
        for name in (OK, OTHER, DONE):  # BROKEN has no scan file: its processing fails at the first step
            self.reader.add_file(f"{EXPORT}/{name}/{name}_aefi.csv", samples)
        self.export = _Export(names_with_steps)
        self.catalog = AcquisitionCatalogService(self.export)
        self.writers, self.calls, self.requests = {}, [], []
        self.view = FakeAcquisitionsView()
        self.parameters = ProcessingParameters(rotation_angles=rotation_angles)
        self.presenter = AcquisitionsPresenter(
            self.view, self.catalog, self._processor_for, lambda: self.parameters, EXPORT,
        )

    def _processor_for(self, acquisition_file):
        name = acquisition_file.rsplit("/", 1)[1][:-3]
        self.calls.append(name)
        writer = self.writers[name] = _Writer(self.export, name)
        return _RecordingService(self.reader, writer, self.requests), writer


@pytest.fixture
def parts():
    return _Parts()


def test_opening_lists_each_acquisition_with_its_type_object_and_state_and_computes_nothing(parts):
    parts.presenter.refresh()

    row = parts.view.row(OK)
    assert (row.kind, row.state, row.detail) == ("pas à pas", "à recalculer", "jamais traitée")
    # The folder name says "ok", the parameters say nothing: the name is never read as the object.
    assert (row.group, row.acquired_at, row.measured_object, row.lift_off) == ("—", "inconnue", "non renseigné", "non renseigné")
    assert parts.view.row(OTHER).kind == "à la volée"
    assert parts.view.row(DONE).state == "traitée"
    assert parts.calls == [] and parts.writers == {}


def test_opening_writes_the_state_of_each_acquisition_in_the_journal(parts, caplog):
    with caplog.at_level(logging.INFO):
        parts.presenter.refresh()

    lines = [r.getMessage() for r in caplog.records if r.getMessage().startswith("acquisition.state ")]
    assert f"acquisition.state scan={OK} state=à recalculer detail=jamais traitée" in lines
    assert f"acquisition.state scan={DONE} state=traitée detail=" in lines
    assert len(lines) == 4
    assert parts.calls == []


def test_an_export_without_acquisition_says_so_in_the_journal(caplog):
    class Empty:
        def list_acquisitions(self, export_folder):
            return []

    view = FakeAcquisitionsView()
    presenter = AcquisitionsPresenter(view, AcquisitionCatalogService(Empty()), None, lambda: None, "/absent")

    with caplog.at_level(logging.WARNING):
        presenter.refresh()

    assert view.rows == []
    assert any(r.levelno == logging.WARNING and r.getMessage().startswith("acquisitions.none_found export=/absent") for r in caplog.records)


def test_choosing_an_acquisition_tells_the_listener_which_one_and_where_its_steps_live(parts):
    chosen = []
    parts.presenter.when_acquisition_chosen(lambda name, file: chosen.append((name, file)))
    parts.presenter.refresh()

    parts.view.selection_changed.emit([OTHER, OK])

    assert chosen == [(OTHER, f"{EXPORT}/{OTHER}/{OTHER}.h5")]


def test_a_new_acquisition_of_its_export_is_listed_selected_and_shown_without_computing(parts):
    chosen = []
    parts.presenter.when_acquisition_chosen(lambda name, file: chosen.append(name))
    parts.presenter.refresh()

    covered = parts.presenter.reveal(f"{EXPORT}/{OTHER}")

    assert covered is True
    assert parts.view.selected == OTHER
    assert chosen == [OTHER]
    assert parts.calls == []


def test_a_folder_outside_its_export_is_left_to_another_window(parts):
    parts.presenter.refresh()

    assert parts.presenter.reveal("/other_export/20261116_stepScan_x") is False
    assert not hasattr(parts.view, "selected")


def test_a_folder_of_its_export_not_listed_yet_is_still_covered_and_said_in_the_journal(parts, caplog):
    with caplog.at_level(logging.WARNING):
        covered = parts.presenter.reveal(f"{EXPORT}/20261116_stepScan_without_parameters")

    assert covered is True
    assert not hasattr(parts.view, "selected")
    assert any(r.getMessage().startswith("acquisition.reveal_not_listed") for r in caplog.records)


def test_the_process_button_calls_the_service_once_per_acquisition_to_recompute_and_stores_the_five_steps(parts):
    parts.presenter.refresh()

    parts.view.process_pending_requested.emit()

    assert sorted(parts.calls) == sorted([OK, OTHER, BROKEN])  # DONE is up to date
    for name in (OK, OTHER):
        stored = [parts.writers[name].load_step(step) for step in STEP_NAMES
                  if step != LINE_COMPENSATED]  # read back through the port; the points are not numbered
        assert len(stored) == 5
    assert parts.view.row(OK).state == "traitée" and parts.view.row(OTHER).state == "traitée"


def test_a_failing_acquisition_does_not_stop_the_next_ones_and_the_balance_names_the_failed_step(parts, caplog):
    parts.presenter.refresh()

    with caplog.at_level(logging.DEBUG):
        parts.view.process_pending_requested.emit()

    row = parts.view.row(BROKEN)
    assert row.state == "en échec" and "étape load_csv" in row.detail and "not found" in row.detail
    assert parts.view.row(OK).state == "traitée" and parts.view.row(OTHER).state == "traitée"  # the ones after BROKEN too
    messages = [r.getMessage() for r in caplog.records]
    assert any(m.startswith(f"scan.failed scan={BROKEN} error_type=FileNotFoundError step=load_csv") for m in messages)
    assert any("rotation_origin=ideal_template" in m and OK in m for m in messages)
    assert f"scan.up_to_date scan={DONE} action=none" in messages
    finished = [r for r in caplog.records if r.getMessage().startswith("sync.finished")]
    assert finished[0].levelno == logging.WARNING
    assert "processed=2 skipped=1 failed=1" in finished[0].getMessage()
    assert f"{BROKEN}:load_csv" in finished[0].getMessage()


def test_a_balance_without_failure_is_an_information(caplog):
    parts = _Parts(names_with_steps=(DONE, BROKEN))
    parts.reader.add_file(f"{EXPORT}/{BROKEN}/{BROKEN}_aefi.csv", parts.reader.read(f"{EXPORT}/{OK}/{OK}_aefi.csv"))
    parts.presenter.refresh()

    with caplog.at_level(logging.INFO):
        parts.presenter.process_pending()

    finished = [r for r in caplog.records if r.getMessage().startswith("sync.finished")]
    assert finished[0].levelno == logging.INFO and "processed=2 skipped=2 failed=0" in finished[0].getMessage()


def test_the_selection_button_processes_the_selected_acquisitions_even_when_up_to_date(parts):
    parts.presenter.refresh()
    parts.view.selection_changed.emit([DONE])

    parts.view.process_selection_requested.emit()

    assert parts.calls == [DONE] and len(parts.writers[DONE].processing_history()) == 5


def test_forcing_processes_every_acquisition(parts):
    parts.presenter.process_pending(force=True)

    assert sorted(parts.calls) == sorted([OK, OTHER, BROKEN, DONE])


def test_a_listener_is_told_when_a_batch_is_over_with_the_new_states_already_shown(parts):
    states_seen = []
    parts.presenter.when_processed(lambda: states_seen.append(parts.view.row(OK).state))
    parts.presenter.refresh()

    parts.presenter.process_pending()

    assert states_seen == ["traitée"]


def test_a_failure_stays_after_the_batch_until_a_success_replaces_it(parts):
    parts.presenter.process_pending()
    assert parts.view.row(BROKEN).state == "en échec"

    parts.reader.add_file(f"{EXPORT}/{BROKEN}/{BROKEN}_aefi.csv", parts.reader.read(f"{EXPORT}/{OK}/{OK}_aefi.csv"))
    parts.view.selection_changed.emit([BROKEN])
    parts.view.process_selection_requested.emit()

    assert parts.view.row(BROKEN).state == "traitée"


def test_opening_the_folder_opens_the_selected_acquisition_or_else_the_export(parts):
    parts.presenter.refresh()

    parts.view.open_folder_requested.emit()
    parts.view.selection_changed.emit([OK])
    parts.view.open_folder_requested.emit()

    assert parts.view.opened_folders == [EXPORT, f"{EXPORT}/{OK}"]


def test_a_row_names_the_group_date_object_and_lift_off_from_the_parameters():
    from dataclasses import replace
    from datetime import datetime, timedelta, timezone

    parts = _Parts()
    listed = parts.export.list_acquisitions
    started = datetime(2026, 11, 13, 20, 40, 52, tzinfo=timezone(timedelta(hours=1)))
    parts.export.list_acquisitions = lambda folder: [
        replace(r, group="WATER", acquired_at=started, measured_object="bouteille_cristalline", lift_off_mm=25.0)
        if r.name == OK else r for r in listed(folder)
    ]

    parts.presenter.refresh()

    row = parts.view.row(OK)
    assert (row.group, row.acquired_at, row.measured_object, row.lift_off) == (
        "WATER", "13/11/2026 20:40", "bouteille_cristalline", "25 mm")


def test_an_acquisition_whose_file_gives_angles_is_processed_with_them_and_the_journal_says_so(caplog):
    from ....domain.acquisition_record.value_objects.applied_rotation.applied_rotation import AppliedRotation

    parts = _Parts(names_with_steps=())
    parts.export.rotations[OK] = AppliedRotation((34.9, 45.7, -5.3), "extrinsic", "ZYX", "sources_to_sensor", origin="calibrated")
    parts.presenter.refresh()

    with caplog.at_level(logging.INFO):
        parts.view.process_pending_requested.emit()

    sent = {request.acquisition_file.rsplit("/", 1)[1][:-3]: request for request in parts.requests}
    assert sent[OK].applied_rotation_angles == (34.9, 45.7, -5.3)
    assert sent[OTHER].applied_rotation_angles is None  # no file: the requested (ideal) angles stay
    assert sent[OTHER].parameters.rotation_angles == (0.0, 0.0, 45.0)
    messages = [r.getMessage() for r in caplog.records if r.getMessage().startswith("scan.processing")]
    ok = next(m for m in messages if f"scan={OK} " in m)
    other = next(m for m in messages if f"scan={OTHER} " in m)
    assert "rotation_source=acquisition_parameters" in ok and "rotation_origin=calibrated" in ok and "(34.9, 45.7, -5.3)" in ok
    assert "rotation_source=template" in other and "rotation_origin=ideal_template" in other


def test_a_rotation_the_file_describes_but_the_application_refuses_falls_back_on_the_requested_angles_with_a_warning(caplog):
    parts = _Parts(names_with_steps=())
    parts.export.rotation_problems[OK] = "convention de rotation non prise en charge (intrinsic, ZYX, sources_to_sensor)"
    parts.presenter.refresh()

    with caplog.at_level(logging.INFO):
        parts.view.process_pending_requested.emit()

    request = next(r for r in parts.requests if OK in r.acquisition_file)
    assert request.applied_rotation_angles is None
    warnings = [r for r in caplog.records if r.getMessage().startswith("scan.rotation_fallback")]
    assert len(warnings) == 1 and warnings[0].levelno == logging.WARNING
    assert f"scan={OK}" in warnings[0].getMessage() and "intrinsic" in warnings[0].getMessage()


def test_a_listener_of_the_chosen_status_receives_the_whole_status_and_is_told_when_nothing_is_selected(parts):
    from ....domain.acquisition_record.value_objects.applied_rotation.applied_rotation import AppliedRotation

    parts.export.rotations[OTHER] = AppliedRotation((1.0, 2.0, 3.0), "extrinsic", "ZYX", "sources_to_sensor")
    seen, cleared = [], []
    parts.presenter.when_status_chosen(seen.append, lambda: cleared.append(True))
    parts.presenter.refresh()

    parts.view.selection_changed.emit([OTHER])
    parts.view.selection_changed.emit([])

    assert [status.name for status in seen] == [OTHER]
    assert seen[0].applied_rotation.angles == (1.0, 2.0, 3.0) and seen[0].acquisition_file.endswith(f"{OTHER}.h5")
    assert cleared == [True]
