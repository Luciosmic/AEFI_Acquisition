import csv
import hashlib
import json
import lzma
import shutil
import tempfile
import unittest
from pathlib import Path

from infrastructure.persistence.csv_scan_export_port import CsvScanExportPort
from infrastructure.persistence._tests import make_scan_acquisition_parameters


class TestCsvScanExportPortFieldData(unittest.TestCase):
    """Electric field data must land in a readable sidecar CSV, flattened per component."""

    def setUp(self):
        self.tmp_dir = Path(tempfile.mkdtemp())
        self.port = CsvScanExportPort()

    def tearDown(self):
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_write_field_point_creates_separate_file_named_after_probe(self):
        self.port.configure(str(self.tmp_dir), "scan", metadata={})
        self.port.start()
        self.port.configure_field_data(n_components=2, probe_info={"probe_label": "narda_ep600", "n_components": 2})

        self.port.write_field_point({
            "scan_id": "abc",
            "point_index": 0,
            "x": 1.0,
            "y": 2.0,
            "field_components": (3.0, 4.0),
            "field_std_dev_components": (0.1, 0.2),
        })
        self.port.stop()

        # Both files land in the same acquisition folder (one bounded context
        # per acquisition), named timestamp_stepScan_<name>_<device>.
        main_files = list(self.tmp_dir.glob("*_stepScan_*/*_stepScan_scan_aefi.csv.xz"))
        field_files = list(self.tmp_dir.glob("*_stepScan_*/*_stepScan_scan_narda_ep600.csv"))
        self.assertEqual(len(field_files), 1)
        # Field data must be a distinct file from the main aefi_device export.
        self.assertNotEqual(main_files, field_files)
        self.assertEqual(main_files[0].parent, field_files[0].parent)

        with field_files[0].open(newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))

        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["field_component_0"], "3.0")
        self.assertEqual(row["field_component_1"], "4.0")
        self.assertEqual(row["field_std_dev_component_0"], "0.1")
        self.assertEqual(row["field_std_dev_component_1"], "0.2")
        self.assertNotIn("field_components", row)

    def test_write_field_point_expands_baseline_components(self):
        self.port.configure(str(self.tmp_dir), "scan", metadata={})
        self.port.start()
        self.port.configure_field_data(n_components=1, probe_info={"probe_label": "narda_ep600", "n_components": 1})

        self.port.write_field_point({
            "scan_id": "abc",
            "point_index": 0,
            "x": 1.0,
            "y": 2.0,
            "field_components": (0.9,),
            "field_std_dev_components": None,
            "baseline_field_components": (0.1,),
            "baseline_field_std_dev_components": None,
        })
        self.port.stop()

        field_files = list(self.tmp_dir.glob("*_stepScan_*/*_stepScan_scan_narda_ep600.csv"))
        with field_files[0].open(newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))

        row = rows[0]
        self.assertEqual(row["field_component_0"], "0.9")
        self.assertEqual(row["baseline_field_component_0"], "0.1")
        self.assertNotIn("baseline_field_components", row)

    def test_write_field_point_no_baseline_columns_when_not_differential(self):
        # ponytail: no baseline_field_component_N column when the scan never
        # provides baseline data — first-row-establishes-columns, same as
        # every other dynamic field on this port. Upgrade to always-present
        # empty columns if a downstream consumer needs a stable schema
        # across differential/non-differential exports.
        self.port.configure(str(self.tmp_dir), "scan", metadata={})
        self.port.start()
        self.port.configure_field_data(n_components=1, probe_info={"probe_label": "narda_ep600", "n_components": 1})

        self.port.write_field_point({
            "scan_id": "abc",
            "point_index": 0,
            "x": 1.0,
            "y": 2.0,
            "field_components": (0.9,),
            "field_std_dev_components": None,
            "baseline_field_components": None,
            "baseline_field_std_dev_components": None,
        })
        self.port.stop()

        field_files = list(self.tmp_dir.glob("*_stepScan_*/*_stepScan_scan_narda_ep600.csv"))
        with field_files[0].open(newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))

        self.assertNotIn("baseline_field_component_0", rows[0])


class TestCsvScanExportPortMetadata(unittest.TestCase):
    """Acquisition metadata must land as a readable JSON in the acquisition folder."""

    def setUp(self):
        self.tmp_dir = Path(tempfile.mkdtemp())
        self.port = CsvScanExportPort()

    def tearDown(self):
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def _document(self):
        json_files = list(self.tmp_dir.glob("*_stepScan_*/*_stepScan_scan_acquisition-parameters.json"))
        self.assertEqual(len(json_files), 1)
        with json_files[0].open(encoding="utf-8") as f:
            return json.load(f)

    def test_start_document_is_schema_1_1_and_still_running(self):
        self.port.configure(str(self.tmp_dir), "scan", metadata={})
        self.port.start()
        self.port.write_acquisition_parameters(make_scan_acquisition_parameters())

        data = self._document()
        self.port.stop()
        self.assertEqual(data["schema"]["version"], "1.10")
        self.assertEqual(data["provenance"]["activity"]["status"], "running")
        self.assertEqual(data["procedure"]["step_scan"]["pattern"], "SERPENTINE")
        # Files are listed only once the acquisition has ended; the document lists itself by its real name.
        self.assertEqual(len(data["data"]["files"]), 1)
        self.assertRegex(data["data"]["files"][0]["name"], r"^\d{4}-\d{2}-\d{2}_\d{6}_stepScan_scan_acquisition-parameters\.json$")

    def test_final_document_written_after_stop_lists_and_hashes_every_file(self):
        self.port.configure(str(self.tmp_dir), "scan", metadata={})
        self.port.start()
        self.port.write_point({"x": 1.0, "y": 2.0})
        self.port.stop()
        self.port.write_acquisition_parameters(make_scan_acquisition_parameters(ended=True))

        data = self._document()
        self.assertEqual(data["provenance"]["activity"]["status"], "completed")
        files = {f["name"].rsplit("_", 1)[-1]: f for f in data["data"]["files"]}
        self.assertNotIn("aefi.csv", files)
        self.assertNotIn("events.jsonl", files)
        # The data file is listed as its archive, with the hash of the archive and of the CSV it holds.
        archive = next(self.tmp_dir.glob("*_stepScan_*/*_aefi.csv.xz"))
        self.assertEqual(files["aefi.csv.xz"]["format"], "CSV (xz)")
        self.assertEqual(files["aefi.csv.xz"]["sha256"], hashlib.sha256(archive.read_bytes()).hexdigest())
        self.assertEqual(
            files["aefi.csv.xz"]["decompressed_sha256"], hashlib.sha256(lzma.decompress(archive.read_bytes())).hexdigest()
        )
        self.assertEqual(len(files["logs.log.xz"]["decompressed_sha256"]), 64)
        # The logs are listed as the archive they are, with its own size and hash.
        self.assertIn("logs.log.xz", files)
        self.assertNotIn("logs.log", files)
        self.assertEqual(files["logs.log.xz"]["format"], "text (xz)")
        self.assertEqual(len(files["logs.log.xz"]["sha256"]), 64)
        # 1.7: the acquisition writes no .h5; the post-processing creates its own, never listed here.
        self.assertNotIn("HDF5", {f["format"] for f in data["data"]["files"]})
        self.assertFalse([name for name in files if name.endswith(".h5")])


class TestCsvScanExportPortLogs(unittest.TestCase):
    """App logs emitted during a scan must land next to its data."""

    def setUp(self):
        self.tmp_dir = Path(tempfile.mkdtemp())
        self.port = CsvScanExportPort()

    def tearDown(self):
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_logs_between_start_and_stop_land_in_acquisition_folder_as_an_xz_archive(self):
        import logging
        logging.getLogger().setLevel(logging.INFO)
        self.port.configure(str(self.tmp_dir), "scan", metadata={})
        self.port.start()
        logging.getLogger("some.module").info("during scan")
        self.port.stop()
        logging.getLogger("some.module").info("after scan")

        # One archive replaces the plain log: never both.
        self.assertEqual(list(self.tmp_dir.glob("*_stepScan_*/*_stepScan_scan_logs.log")), [])
        log_files = list(self.tmp_dir.glob("*_stepScan_*/*_stepScan_scan_logs.log.xz"))
        self.assertEqual(len(log_files), 1)
        with lzma.open(log_files[0], "rt", encoding="utf-8") as f:
            content = f.read()
        self.assertIn("during scan", content)
        self.assertNotIn("after scan", content)

    def test_a_failed_compression_keeps_the_plain_log(self):
        import logging
        from unittest import mock
        logging.getLogger().setLevel(logging.INFO)
        self.port.configure(str(self.tmp_dir), "scan", metadata={})
        self.port.start()
        logging.getLogger("some.module").info("during scan")
        with mock.patch("infrastructure.persistence.csv_scan_export_port.lzma.open", side_effect=OSError("disk full")):
            self.port.stop()

        plain = list(self.tmp_dir.glob("*_stepScan_*/*_stepScan_scan_logs.log"))
        self.assertEqual(len(plain), 1)
        self.assertIn("during scan", plain[0].read_text(encoding="utf-8"))
        self.assertEqual(list(self.tmp_dir.glob("*_stepScan_*/*.xz")), [])
        self.assertEqual(list(self.tmp_dir.glob("*_stepScan_*/*.tmp")), [])

    def test_a_scan_writes_no_events_file(self):
        self.port.configure(str(self.tmp_dir), "scan", metadata={})
        self.port.start()
        self.port.stop()

        self.assertEqual(list(self.tmp_dir.glob("*_stepScan_*/*events*")), [])
        self.assertFalse(hasattr(self.port, "write_event"))


class TestCsvScanExportPortDataFile(unittest.TestCase):
    """The data file is written plain during the acquisition, then replaced by one `.csv.xz` archive
    at stop(), only once the archive is proven to decompress to the same bytes."""

    POINTS = ({"x": 1.0, "y": 2.0, "voltage_x_in_phase": 1e-6}, {"x": 1.5, "y": 2.0, "voltage_x_in_phase": -3.25e-7})

    def setUp(self):
        self.tmp_dir = Path(tempfile.mkdtemp())
        self.port = CsvScanExportPort()

    def tearDown(self):
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def _acquire(self, acquisition_kind="stepScan"):
        self.port.configure(str(self.tmp_dir), "scan", metadata={}, acquisition_kind=acquisition_kind)
        self.port.start()
        for point in self.POINTS:
            self.port.write_point(point)
        plain = self.port.get_output_path()
        written = plain.read_bytes()
        return plain, written

    def test_the_data_csv_is_replaced_by_an_xz_archive_pandas_reads_back_identical(self):
        import pandas as pd

        plain, written = self._acquire()
        expected = pd.read_csv(plain)
        self.port.stop()

        self.assertFalse(plain.exists())
        archive = plain.with_name(plain.name + ".xz")
        self.assertEqual(lzma.decompress(archive.read_bytes()), written)
        pd.testing.assert_frame_equal(pd.read_csv(archive), expected)

    def test_a_time_series_data_file_is_archived_too(self):
        plain, written = self._acquire(acquisition_kind="timeSeries")
        self.port.stop()

        self.assertRegex(plain.name, r"_timeSeries_scan_aefi\.csv$")
        self.assertEqual(lzma.decompress(plain.with_name(plain.name + ".xz").read_bytes()), written)

    def test_the_output_path_is_the_file_being_written_then_the_kept_archive(self):
        plain, _ = self._acquire()
        self.assertEqual(plain.suffix, ".csv")
        self.port.stop()

        self.assertEqual(self.port.get_output_path(), plain.with_name(plain.name + ".xz"))
        self.assertTrue(self.port.get_output_path().exists())

    def test_an_archive_that_does_not_decompress_to_the_same_bytes_keeps_the_plain_csv(self):
        from unittest import mock

        plain, written = self._acquire()
        with mock.patch(
            "infrastructure.persistence.csv_scan_export_port.decompressed_sha256", return_value="0" * 64
        ):
            self.port.stop()

        self.assertEqual(plain.read_bytes(), written)
        self.assertEqual(self.port.get_output_path(), plain)
        folder = plain.parent
        self.assertEqual(list(folder.glob("*_aefi.csv.xz*")), [])


class TestCsvScanExportPortSidecars(unittest.TestCase):
    """The accelerometer stream is archived at the end of the scan; the stabilization table stays a plain CSV."""

    COLUMNS = ("accelerometer_sample_index", "acceleration_x")

    def setUp(self):
        self.tmp_dir = Path(tempfile.mkdtemp())
        self.port = CsvScanExportPort()

    def tearDown(self):
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def _folder(self):
        folders = list(self.tmp_dir.glob("*_stepScan_*"))
        self.assertEqual(len(folders), 1)
        return folders[0]

    def test_accelerometer_is_one_xz_archive_replacing_the_plain_csv(self):
        self.port.configure(str(self.tmp_dir), "scan", metadata={})
        self.port.start()
        self.port.open_sidecar("accelerometer", self.COLUMNS)
        self.port.write_sidecar_row("accelerometer", {"accelerometer_sample_index": 0, "acceleration_x": 9.81})
        self.port.write_sidecar_row("accelerometer", {"accelerometer_sample_index": 1, "acceleration_x": 9.80})
        self.port.stop()

        folder = self._folder()
        self.assertEqual(list(folder.glob("*_accelerometer.csv")), [])
        archives = list(folder.glob("*_stepScan_scan_accelerometer.csv.xz"))
        self.assertEqual(len(archives), 1)
        with lzma.open(archives[0], "rt", newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual([r["acceleration_x"] for r in rows], ["9.81", "9.8"])

    def test_column_stabilization_table_stays_a_plain_csv(self):
        self.port.configure(str(self.tmp_dir), "scan", metadata={})
        self.port.start()
        self.port.open_sidecar("column-stabilization", ("wait_index",))
        self.port.write_sidecar_row("column-stabilization", {"wait_index": 0})
        self.port.stop()

        folder = self._folder()
        self.assertEqual(len(list(folder.glob("*_column-stabilization.csv"))), 1)
        self.assertEqual(list(folder.glob("*_column-stabilization.csv.xz")), [])

    def test_a_row_arriving_after_stop_is_dropped_not_written_into_the_archive(self):
        self.port.configure(str(self.tmp_dir), "scan", metadata={})
        self.port.start()
        self.port.open_sidecar("accelerometer", self.COLUMNS)
        self.port.stop()

        self.assertFalse(self.port.write_sidecar_row("accelerometer", {"accelerometer_sample_index": 9, "acceleration_x": 0.0}))


if __name__ == "__main__":
    unittest.main()
