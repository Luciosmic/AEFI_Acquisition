"""
FakeHdf5StepWriter - Keeps the steps in memory (see fake_hdf5_step_writer_intention.md).
"""

from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from ....application.post_processing_service.dtos.scan_samples_dto import ScanSamplesDTO
from ....application.post_processing_service.dtos.source_record_dto import SourceRecordDTO
from ....application.post_processing_service.ports.i_step_writer import IStepWriter


class FakeHdf5StepWriter(IStepWriter):
    def __init__(self) -> None:
        self.source: Optional[SourceRecordDTO] = None
        self.raw_scan: Optional[ScanSamplesDTO] = None
        self.jump_compensation: Optional[Dict[str, Any]] = None
        self.line_compensation: Optional[Dict[str, Any]] = None
        self.filled_points: Dict[str, np.ndarray] = {}
        self.closed = False
        self._steps: Dict[str, Tuple[np.ndarray, Dict[str, Any]]] = {}
        self._history: List[str] = []

    def record_source(self, source: SourceRecordDTO) -> None:
        self.source = source

    def save_raw_scan(self, samples: ScanSamplesDTO) -> None:
        self.raw_scan = samples

    def save_step(self, step_name: str, data: np.ndarray, metadata: Dict[str, Any]) -> None:
        self._steps[step_name] = (np.array(data), dict(metadata or {}))
        self._history.append(f"{step_name} @ {datetime.now().isoformat()}")

    def save_jump_compensation(self, record: Dict[str, Any]) -> None:
        self.jump_compensation = dict(record)

    def save_line_compensation(self, record: Dict[str, Any]) -> None:
        self.line_compensation = dict(record)

    def save_filled_points(self, step_name: str, mask: np.ndarray) -> None:
        if step_name not in self._steps:
            raise KeyError(f"Processing step '{step_name}' not found in HDF5 file.")
        self.filled_points[step_name] = np.array(mask, dtype=bool)
        self._steps[step_name][1]['filled_points'] = int(np.count_nonzero(mask))

    def load_step(self, step_name: str) -> Tuple[np.ndarray, Dict[str, Any]]:
        if step_name not in self._steps:
            raise KeyError(f"Processing step '{step_name}' not found in HDF5 file.")
        data, metadata = self._steps[step_name]
        return np.array(data), dict(metadata)

    def processing_history(self) -> List[str]:
        return list(self._history)

    def close(self) -> None:
        self.closed = True
