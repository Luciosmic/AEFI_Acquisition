import hashlib
import lzma

import numpy as np
import pytest

from ....application.post_processing_service.dtos.scan_samples_dto import ScanSamplesDTO
from ..csv_scan_reader import CsvScanReader
from .csv_scan_reader_contract import CsvScanReaderContract


class TestCsvScanReader(CsvScanReaderContract):
    @pytest.fixture(autouse=True)
    def _folder(self, tmp_path):
        self.folder = tmp_path

    def path_of(self, name):
        return str(self.folder / name)

    def reader_holding(self, name, samples):
        header = ['x', 'y', *samples.channel_names]
        values = samples.values
        if samples.acquisition_order is not None:
            header, values = [*header, 'point_index'], np.column_stack([values, samples.acquisition_order])
        rows = [",".join(repr(float(v)) for v in (x, y, *vals)) for x, y, vals in zip(samples.x, samples.y, values)]
        (self.folder / name).write_text("\n".join([",".join(header), *rows]) + "\n", encoding="utf-8")
        return CsvScanReader()

    def reader_without_files(self):
        return CsvScanReader()

    def test_columns_are_ordered_like_the_pipeline_expects_whatever_the_file_order(self):
        (self.folder / "shuffled.csv").write_text(
            "voltage_z_in_phase,y,x,voltage_x_in_phase\n9.0,0.0,0.0,1.0\n", encoding="utf-8"
        )

        read = CsvScanReader().read(self.path_of("shuffled.csv"))

        assert tuple(read.channel_names) == ('voltage_x_in_phase', 'voltage_z_in_phase')
        assert np.array_equal(read.values, np.array([[1.0, 9.0]]))

    def test_the_sha256_of_the_file_read_comes_with_the_points(self):
        (self.folder / "scan_aefi.csv").write_text("x,y,voltage_x_in_phase\n0.0,0.0,1.0\n", encoding="utf-8")

        read = CsvScanReader().read(self.path_of("scan_aefi.csv"))

        assert read.sha256 == hashlib.sha256((self.folder / "scan_aefi.csv").read_bytes()).hexdigest()

    def test_an_xz_archive_reads_like_the_csv_it_holds_and_is_hashed_as_the_file_read(self):
        text = "x,y,voltage_x_in_phase\n0.0,0.0,1.0\n0.5,0.0,-2.5e-07\n"
        (self.folder / "scan_aefi.csv").write_text(text, encoding="utf-8")
        (self.folder / "scan_aefi.csv.xz").write_bytes(lzma.compress(text.encode("utf-8")))

        plain = CsvScanReader().read(self.path_of("scan_aefi.csv"))
        archived = CsvScanReader().read(self.path_of("scan_aefi.csv.xz"))

        assert archived.channel_names == plain.channel_names
        assert np.array_equal(archived.x, plain.x) and np.array_equal(archived.y, plain.y)
        assert np.array_equal(archived.values, plain.values)
        assert archived.sha256 == hashlib.sha256((self.folder / "scan_aefi.csv.xz").read_bytes()).hexdigest()
