"""
Field map service — the stored steps of an acquisition, as maps (see field_map_service_intention.md).
"""

import json
import logging
from typing import Any, Dict, List, Optional, Tuple

from ...domain.processing.grid_builder.grid_builder import VOLTAGE_CHANNELS
from ...domain.processing.phase_calibrator.phase_calibrator import MEAN_OF_STRONG_AXES
from ...domain.processing.processing_steps.processing_steps import PHASE_CALIBRATED, PREPROCESSED, STEP_NAMES
from .dtos.field_map_dto import FieldMapDTO
from .dtos.jump_compensation_dto import JumpCompensationDTO
from .dtos.load_step_dto import LoadStepDTO
from .dtos.primary_field_reference_dto import PrimaryFieldReferenceDTO
from .dtos.steps_request_dto import StepsRequestDTO
from .i_api_field_map_service import IApiFieldMapService
from .ports.i_step_reader import IStepReader

logger = logging.getLogger(__name__)

_DEFAULT_EXTENT = [0, 1, 0, 1]


def _processing_order(names: List[str]) -> Tuple[str, ...]:
    known = [name for name in STEP_NAMES if name in names]
    others = sorted(name for name in names if name not in STEP_NAMES)
    return tuple(known + others)


def _decoded(value: Any) -> Any:
    """A list stored as a JSON string comes back as a list; anything else is left as it is."""
    if isinstance(value, str):
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return value
    return value


def _stored_reference(metadata: Dict[str, Any]) -> Optional[PrimaryFieldReferenceDTO]:
    """The reference as the calibration stored it: the border, or the pixel (`reference_point`) of a file from before it.
    None when the file does not tell."""
    if 'reference_method' in metadata:
        sources = _decoded(metadata.get('phase_angle_sources')) or {}
        return PrimaryFieldReferenceDTO(
            method=str(metadata['reference_method']), border_width=int(metadata['border_width']),
            axes_with_mean_angle=tuple(axis for axis, source in sources.items() if source == MEAN_OF_STRONG_AXES),
        )
    if 'reference_point' in metadata:
        # The calibration moved to the nearest measured point when the pixel asked for had none.
        angles = _decoded(metadata.get('phase_angles')) or {}
        row, column = angles.get('reference_used') or _decoded(metadata['reference_point'])
        return PrimaryFieldReferenceDTO(method='pixel', pixel=(int(row), int(column)))
    return None


class FieldMapService(IApiFieldMapService):
    def __init__(self, step_reader: IStepReader):
        self._step_reader = step_reader

    def list_steps(self, request: StepsRequestDTO) -> Tuple[str, ...]:
        return _processing_order(self._step_reader.list_steps(request.acquisition_file))

    def load_step(self, request: LoadStepDTO) -> FieldMapDTO:
        stored = self._step_reader.read_step(request.acquisition_file, request.step_name)
        data, metadata = stored.data, stored.metadata
        channels = _decoded(metadata.get('channel_names'))
        if not channels or not isinstance(channels, list) or len(channels) != data.shape[2]:
            channels = list(VOLTAGE_CHANNELS[:data.shape[2]])
            logger.warning(
                "step.channel_names_defaulted path=%s step=%s channels=%s",
                request.acquisition_file, request.step_name, channels,
            )
        grids: Dict[str, Any] = {name: data[:, :, i] for i, name in enumerate(channels) if i < data.shape[2]}

        extent = _decoded(metadata.get('extent', _DEFAULT_EXTENT))
        if isinstance(extent, str):
            logger.warning(
                "step.extent_unreadable path=%s step=%s extent=%r", request.acquisition_file, request.step_name, extent
            )
            extent = _DEFAULT_EXTENT
        left, right, bottom, top = (float(v) for v in extent)
        return FieldMapDTO(
            step_name=request.step_name, grids=grids, extent=(left, right, bottom, top), metadata=dict(metadata),
            primary_field_reference=self._reference(request, metadata),
            jump_compensation=self._jumps(request, metadata),
        )

    def _jumps(self, request: LoadStepDTO, metadata: Dict[str, Any]) -> Optional[JumpCompensationDTO]:
        if request.step_name == PREPROCESSED:
            return None
        record = self._step_reader.read_jump_compensation(request.acquisition_file)
        if record is None:
            return None
        return JumpCompensationDTO(
            applied=bool(record['applied']), reason=str(record['reason']),
            compensated_jumps=int(record['compensated_jumps']), empty_points=int(record['empty_points']),
            filled_points=int(metadata.get('filled_points', 0)),
        )

    def _reference(self, request: LoadStepDTO, metadata: Dict[str, Any]) -> Optional[PrimaryFieldReferenceDTO]:
        """The reference the shown step rests on. It is read where the calibration stored it: the later steps of an
        older file do not repeat it."""
        if request.step_name == PREPROCESSED:
            return None
        if request.step_name != PHASE_CALIBRATED:
            if PHASE_CALIBRATED not in self._step_reader.list_steps(request.acquisition_file):
                return None
            metadata = self._step_reader.read_step(request.acquisition_file, PHASE_CALIBRATED).metadata
        return _stored_reference(metadata)
