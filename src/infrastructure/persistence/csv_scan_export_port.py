"""
CSV implementation of the scan export port.

Responsibility:
- Implement `IExportPort` to export scan point results to a CSV file.
- Write one row per scan point (position + aggregated measurement + std dev).
- At stop(), keep the data file as one verified `.csv.xz` archive.

Rationale:
- Provide a quick, human-inspectable export format for verification.
"""

from __future__ import annotations

import os
import csv
import hashlib
import json
import logging
import lzma
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional, List, Sequence, TextIO, Tuple

from dataclasses import replace

from application.scan.scan_export_service.dtos.scan_acquisition_parameters_dtos import (
    ScanAcquisitionParametersDTO,
)
from application.scan.scan_export_service.ports.i_scan_export_port import (
    IScanExportPort,
)
from infrastructure.persistence.acquisition_parameters.acquisition_parameters_file import (
    decompressed_sha256,
    describe_file,
    file_format,
    write_document,
)
from infrastructure.persistence.scan_acquisition_parameters_v1_serializer import (
    serialize_scan_acquisition_parameters_v1,
)


logger = logging.getLogger(__name__)

# The data file (`_aefi.csv`), the scan's logs and its accelerometer stream are the largest files
# of the folder: each is written plain while the acquisition runs (a crash leaves it readable),
# then replaced by one `.xz` archive when it ends, once the archive is proven to decompress to the
# same bytes. Preset 6, measured on the lab PC on a real time series (2026-12-08): 0.32 MB/s, ratio 10
# (429 MB -> 43 MB in about 22 min; preset 3: 1.07 MB/s, ratio 7). During that time
# the export stays open and the closing guard holds: lower the preset if closing takes too long.
XZ_PRESET = 6
ARCHIVED_SIDECARS = ("accelerometer",)
_BLOCK = 1 << 20


def _archive_xz(path: Path) -> Path:
    """Replace `path` by `path.xz` and return the file kept. The plain file is deleted only once the
    archive decompresses to its exact bytes (same SHA-256); any failure or mismatch keeps it, and an
    archive is never half-written."""
    archive = path.with_name(path.name + ".xz")
    temporary = archive.with_name(archive.name + ".tmp")
    started = time.monotonic()
    try:
        size = path.stat().st_size
        logger.info("Archiving %s: %d bytes, xz preset %d", path.name, size, XZ_PRESET)
        digest = hashlib.sha256()
        with open(path, "rb") as source, lzma.open(temporary, "wb", preset=XZ_PRESET) as target:
            for block in iter(lambda: source.read(_BLOCK), b""):
                digest.update(block)
                target.write(block)
        if decompressed_sha256(temporary) != digest.hexdigest():
            raise ValueError("the archive does not decompress to the bytes of the plain file")
        os.replace(temporary, archive)
        path.unlink()
    except Exception:
        logger.warning("Could not archive %s; the plain file is kept", path, exc_info=True)
        try:
            temporary.unlink()
        except OSError:
            pass
        return path
    logger.info(
        "Archived %s: %d -> %d bytes, verified, in %.1f s",
        archive.name, size, archive.stat().st_size, time.monotonic() - started,
    )
    return archive


@dataclass
class CsvScanExportPort(IScanExportPort):
    """
    CSV-based implementation of `IExportPort`.

    Notes:
    - By default, files are written under `~/Desktop/AEFI_Acquisition_Exports`
      (configurable via `directory` in `configure`).
    - The caller is responsible for providing a flat `data` dict with
      scalar values in `write_point`.
    """

    # Base directory used when `directory` passed to `configure` is relative or empty.
    base_output_dir: Path = field(
        default_factory=lambda: Path.home() / "Desktop" / "AEFI_Acquisition_Exports"
    )

    _file: Optional[TextIO] = field(init=False, default=None)
    _writer: Optional[csv.DictWriter] = field(init=False, default=None)
    _fieldnames: Optional[List[str]] = field(init=False, default=None)
    _configured_path: Optional[Path] = field(init=False, default=None)
    # The data file as it stands: the plain CSV being written, then the file stop() kept.
    _output_path: Optional[Path] = field(init=False, default=None)
    _dir_path: Optional[Path] = field(init=False, default=None)
    _timestamp: Optional[str] = field(init=False, default=None)

    # Electric field data goes to its own file (named after the probe, e.g.
    # "<timestamp>_narda_ep600.csv") rather than sharing the main file: its
    # points arrive via a separate call (write_field_point), not necessarily
    # in lockstep with write_point, so it can't share write_point's row/columns.
    _field_file: Optional[TextIO] = field(init=False, default=None)
    _field_writer: Optional[csv.DictWriter] = field(init=False, default=None)
    _field_fieldnames: Optional[List[str]] = field(init=False, default=None)
    _field_axis_labels: Optional[List[str]] = field(init=False, default=None)
    _scan_name: Optional[str] = field(init=False, default=None)
    _log_handler: Optional[logging.FileHandler] = field(init=False, default=None)
    _log_path: Optional[Path] = field(init=False, default=None)
    # Sidecar tables (`<timestamp>_<kind>_<name>_<tag>.csv`), fed from other threads
    # (the accelerometer stream): opened, written and closed under one lock.
    _sidecars: Dict[str, Tuple[TextIO, csv.DictWriter]] = field(init=False, default_factory=dict)
    _sidecar_lock: threading.Lock = field(init=False, default_factory=threading.Lock)

    def configure(
        self, directory: str, filename: str, metadata: Dict[str, Any], timestamp: Optional[str] = None,
        acquisition_kind: str = "stepScan",
    ) -> None:
        """
        Configure the export destination and filename.

        - `directory`: if absolute, used as-is; if relative or empty, it is
          resolved under `base_output_dir`.
        - `filename`: acquisition name, `<measured object>_liftoff-<value>mm`
          (without date/time, kind, device tag, or extension; see acquisition_name).
        - `metadata`: currently unused here but kept for API symmetry and
          potential future use (e.g. writing a sidecar JSON file).
        - `timestamp`: reuse a caller-supplied stamp instead of generating
          one, so this port lands in the same acquisition folder as a
          sibling port configured for the same scan.

        One acquisition is one bounded context, so every file it produces
        (this device's data + any probe sidecar file, see
        `configure_field_data`) is written into a single acquisition folder
        `<dir>/YYYY-MM-DD_HHMMSS_<kind>_<name>/`, with files named
        `YYYY-MM-DD_HHMMSS_<kind>_<name>_<device>.csv` (device last), `<kind>` being `stepScan`, `flyScan` or `timeSeries`.
        """
        # Resolve base directory
        if directory:
            dir_path = Path(directory)
            if not dir_path.is_absolute():
                dir_path = self.base_output_dir / dir_path
        else:
            # Use the base_output_dir directly when no directory is provided.
            dir_path = self.base_output_dir

        timestamp = timestamp or datetime.now().strftime("%Y-%m-%d_%H%M%S")
        # "." kept for a decimal lift-off in the name (liftoff-2.5mm).
        safe_base = "".join(
            c for c in filename if c.isalnum() or c in ("-", "_", ".")
        )

        # `_scan_name` carries the kind tag so every per-file name below reads
        # `<timestamp>_<kind>_<name>_...` without repeating it.
        acquisition_dir = dir_path / f"{timestamp}_{acquisition_kind}_{safe_base}"
        acquisition_dir.mkdir(parents=True, exist_ok=True)

        self._dir_path = acquisition_dir
        self._timestamp = timestamp
        self._scan_name = f"{acquisition_kind}_{safe_base}"
        self._configured_path = acquisition_dir / f"{timestamp}_{self._scan_name}_aefi.csv"
        self._output_path = self._configured_path
        logger.debug("CWD: %s", os.getcwd())
        logger.debug("Configured export path (rel): %s", self._configured_path)
        logger.debug("Configured export path (abs): %s", self._configured_path.resolve())
        logger.debug("CSV export configured at %s", self._configured_path)

    def start(self) -> None:
        """
        Open the CSV file and prepare the writer.

        Header is written on the first call to `write_point`, when
        the field names are known from the first data dict.
        """
        if self._configured_path is None:
            raise RuntimeError("CsvScanExportPort.configure() must be called before start().")

        if self._file is not None:
            # Already started; nothing to do.
            return
        
        logger.info("Opening file for writing: %s", self._configured_path)
        self._file = self._configured_path.open(mode="w", newline="", encoding="utf-8")
        # We initialise DictWriter without fieldnames; they will be set on first write.
        self._writer = csv.DictWriter(self._file, fieldnames=[])
        self._fieldnames = None

        # ponytail: root-logger tee for the scan's lifetime — captures every
        # logger.* call app-wide at the level active in the Logs panel, but
        # not bare print() (goes to stdout) nor post-processing logs (they run
        # after stop()). Move to its own port if either is needed.
        log_path = self._dir_path / f"{self._timestamp}_{self._scan_name}_logs.log"
        self._log_path = log_path
        self._log_handler = logging.FileHandler(log_path, encoding="utf-8")
        self._log_handler.setFormatter(
            logging.Formatter("%(asctime)s %(threadName)s %(levelname)s %(name)s: %(message)s")
        )
        logging.getLogger().addHandler(self._log_handler)
        logger.info("Scan logs teed to %s", log_path)

    def write_point(self, data: Dict[str, Any]) -> None:
        """
        Write a single data point to the CSV file.

        The first call uses the keys of `data` as column names and writes
        the header; subsequent calls reuse the same column order.
        """
        if self._file is None or self._writer is None:
            raise RuntimeError("CsvScanExportPort.start() must be called before write_point().")

        if self._fieldnames is None:
            # Establish a stable column order from the first data dict.
            self._fieldnames = list(data.keys())
            self._writer.fieldnames = self._fieldnames  # type: ignore[attr-defined]
            self._writer.writeheader()

        # Only keep known keys to avoid mismatches.
        row = {k: data.get(k, "") for k in self._fieldnames}
        self._writer.writerow(row)
        self._file.flush()
        # print(f"[CsvScanExportPort] Wrote point: {row.get('point_index', '?')}")

    def configure_field_data(self, n_components: int, probe_info: Dict[str, Any]) -> None:
        """
        Open a dedicated `<timestamp>_stepScan_<name>_<probe_label>.csv` file
        for electric field probe data — a separate file from the main
        aefi_device export, landing in the same acquisition folder.

        Must be called before `write_field_point()`. Header is written on the
        first call to `write_field_point`, from that row's own keys.
        """
        if self._dir_path is None or self._timestamp is None:
            raise RuntimeError("CsvScanExportPort.configure() must be called before configure_field_data().")

        probe_label = (probe_info or {}).get("probe_label", "field_probe")
        field_path = self._dir_path / f"{self._timestamp}_{self._scan_name}_{probe_label}.csv"
        logger.info("Field data export path: %s", field_path)
        self._field_file = field_path.open(mode="w", newline="", encoding="utf-8")
        self._field_writer = csv.DictWriter(self._field_file, fieldnames=[])
        self._field_fieldnames = None
        self._field_axis_labels = (probe_info or {}).get("axis_labels")

    def _component_column(self, prefix: str, i: int) -> str:
        """`field_x`/`field_std_dev_x` when the probe's axis_labels are known
        (e.g. Narda EP-601's X/Y/Z), else the generic `field_component_0`."""
        if self._field_axis_labels and i < len(self._field_axis_labels):
            return f"{prefix}_{self._field_axis_labels[i]}"
        return f"{prefix}_component_{i}"

    def write_field_point(self, data: Dict[str, Any]) -> None:
        """
        Write a single electric field measurement point to the sidecar CSV.

        Expects `field_components` (tuple) and `field_std_dev_components`
        (tuple or None), which are flattened into `field_component_0..N` /
        `field_std_dev_component_0..N` columns.
        """
        if self._field_file is None or self._field_writer is None:
            raise RuntimeError("CsvScanExportPort.configure_field_data() must be called before write_field_point().")

        row = {
            k: v for k, v in data.items()
            if k not in (
                "field_components", "field_std_dev_components",
                "baseline_field_components", "baseline_field_std_dev_components",
            )
        }
        for i, c in enumerate(data.get("field_components", ())):
            row[self._component_column("field", i)] = c
        std_devs = data.get("field_std_dev_components")
        if std_devs:
            for i, s in enumerate(std_devs):
                row[self._component_column("field_std_dev", i)] = s
        baseline_components = data.get("baseline_field_components")
        if baseline_components:
            for i, c in enumerate(baseline_components):
                row[self._component_column("baseline_field", i)] = c
        baseline_std_devs = data.get("baseline_field_std_dev_components")
        if baseline_std_devs:
            for i, s in enumerate(baseline_std_devs):
                row[self._component_column("baseline_field_std_dev", i)] = s

        if self._field_fieldnames is None:
            self._field_fieldnames = list(row.keys())
            self._field_writer.fieldnames = self._field_fieldnames  # type: ignore[attr-defined]
            self._field_writer.writeheader()

        out_row = {k: row.get(k, "") for k in self._field_fieldnames}
        self._field_writer.writerow(out_row)
        self._field_file.flush()

    def write_acquisition_parameters(self, parameters: ScanAcquisitionParametersDTO) -> None:
        """Write `<timestamp>_<kind>_<name>_acquisition-parameters.json` (schema 1.0)
        in the acquisition folder. Once the acquisition has ended (called after
        stop()), every file of the folder is listed with its size and SHA-256,
        and each `.xz` archive with the SHA-256 of its decompressed bytes."""
        if self._dir_path is None or self._timestamp is None:
            raise RuntimeError("CsvScanExportPort.configure() must be called before write_acquisition_parameters().")

        path = self._dir_path / f"{self._timestamp}_{self._scan_name}_acquisition-parameters.json"
        if parameters.activity.ended_at is not None:
            produced = sorted(p for p in self._dir_path.iterdir() if p.is_file() and p != path and p.suffix != ".tmp")
            parameters = replace(parameters, files=tuple(describe_file(p, file_format(p)) for p in produced))
        document = serialize_scan_acquisition_parameters_v1(
            parameters, generated_at=datetime.now().astimezone(), document_name=path.name
        )
        write_document(path, document)
        logger.info(
            "Acquisition parameters written: %s activity_id=%s status=%s warnings=%d",
            path, parameters.activity.activity_id, parameters.activity.status, len(document["warnings"]),
        )

    def open_sidecar(self, tag: str, columns: Sequence[str]) -> None:
        """Open `<timestamp>_<kind>_<name>_<tag>.csv` in the acquisition folder, header
        written now. Idempotent per tag; closed by stop()."""
        if self._dir_path is None or self._timestamp is None:
            raise RuntimeError("CsvScanExportPort.configure() must be called before open_sidecar().")
        with self._sidecar_lock:
            if tag in self._sidecars:
                return
            path = self._dir_path / f"{self._timestamp}_{self._scan_name}_{tag}.csv"
            handle = path.open(mode="w", newline="", encoding="utf-8")
            writer = csv.DictWriter(handle, fieldnames=list(columns))
            writer.writeheader()
            self._sidecars[tag] = (handle, writer)
        logger.info("Sidecar export opened: %s", path)

    def write_sidecar_row(self, tag: str, row: Dict[str, Any]) -> bool:
        """Append one row to an open sidecar table. False (row dropped) once it is
        closed: a sample from another thread may land right after stop()."""
        with self._sidecar_lock:
            opened = self._sidecars.get(tag)
            if opened is None:
                return False
            opened[1].writerow(row)
            return True

    def _close_sidecars(self) -> List[str]:
        """Close every open sidecar table; returns their tags."""
        with self._sidecar_lock:
            sidecars, self._sidecars = self._sidecars, {}
        for handle, _ in sidecars.values():
            try:
                handle.flush()
            finally:
                handle.close()
        return list(sidecars)

    def get_output_path(self) -> Optional[Path]:
        """The data file as it stands: the plain `_aefi.csv` being written, then, after
        stop(), the file kept (its `.csv.xz` archive, or the plain CSV if archiving
        failed), until the next configure()."""
        return self._output_path

    def stop(self) -> None:
        """Close the CSV file(s) if open, then archive the data file, the logs and the
        accelerometer stream (a few minutes for a long acquisition)."""
        data_path = self._configured_path
        if self._file is not None:
            try:
                self._file.flush()
            finally:
                self._file.close()

        self._file = None
        self._writer = None
        self._fieldnames = None
        self._configured_path = None
        # _dir_path / _timestamp / _scan_name are kept until the next configure():
        # the final acquisition-parameters document is written after stop(),
        # once every file is closed and can be hashed.

        if self._field_file is not None:
            try:
                self._field_file.flush()
            finally:
                self._field_file.close()

        self._field_file = None
        self._field_writer = None
        self._field_fieldnames = None
        self._field_axis_labels = None

        closed_tags = self._close_sidecars()

        # Closed last so the file releases its Windows lock before
        # ScanExportService may rmtree an empty acquisition folder.
        if self._log_handler is not None:
            logging.getLogger().removeHandler(self._log_handler)
            self._log_handler.close()
            self._log_handler = None

        # Every file is closed: replace the large ones by verified archives. Before the final
        # acquisition-parameters document, which lists and hashes what is really in the folder.
        if data_path is not None and data_path.exists():
            self._output_path = _archive_xz(data_path)
        for tag in closed_tags:
            if tag in ARCHIVED_SIDECARS:
                _archive_xz(self._dir_path / f"{self._timestamp}_{self._scan_name}_{tag}.csv")
        if self._log_path is not None:
            _archive_xz(self._log_path)
            self._log_path = None
