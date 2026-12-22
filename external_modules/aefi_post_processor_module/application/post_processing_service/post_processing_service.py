"""
Post-processing service — the five processing steps of a scan (see post_processing_service_intention.md).
"""

import logging
import os
from typing import Dict, List, Optional

from ...domain.processing.amplitude_subtractor.amplitude_subtractor import PrimaryFieldAmplitudeSubtractor
from ...domain.processing.frame_rotator.frame_rotator import SensorToEFSourcesFrameRotator
from ...domain.processing.grid_builder.grid_builder import GridOrigin, build_scan_grid
from ...domain.processing.interpolator.interpolator import DataInterpolator, filled_points
from ...domain.processing.jump_compensator.jump_compensator import JumpCompensation, compensate_jumps
from ...domain.processing.jump_detector.jump_detector import JumpSettings
from ...domain.processing.line_compensator.line_compensator import LineCompensation, compensate_lines
from ...domain.processing.phase_calibrator.phase_calibrator import PrimaryFieldPhaseCalibrator, axis_angles, turned
from ...domain.processing.processing_steps.processing_steps import (
    AMPLITUDE_SUBTRACTED,
    INTERPOLATED,
    LINE_COMPENSATED,
    PHASE_CALIBRATED,
    PREPROCESSED,
    ROTATED_FRAME,
)
from .dtos.process_scan_dto import ProcessScanDTO
from .dtos.scan_samples_dto import ScanSamplesDTO
from .dtos.source_record_dto import SourceRecordDTO
from .dtos.processing_summary_dto import ProcessingSummaryDTO
from .i_api_post_processing_service import IApiPostProcessingService
from .jump_compensation_record import jump_compensation_record
from .line_compensation_record import line_compensation_record
from .no_acquisition_provenance_reader import NO_ACQUISITION_PROVENANCE
from .no_scan_plan_reader import NO_SCAN_PLAN
from .ports.i_acquisition_provenance_reader import IAcquisitionProvenanceReader
from .ports.i_csv_scan_reader import ICsvScanReader
from .ports.i_scan_plan_reader import IScanPlanReader
from .ports.i_step_writer import IStepWriter

logger = logging.getLogger(__name__)

BORDER_REFERENCE_METHOD = 'border'  # stored with the steps; files from before it hold a `reference_point` instead
ZONE_REFERENCE_METHOD = 'border_by_zone'  # the primary field jumped: one reference per stable zone, the main one stored with the steps
DISABLED = 'disabled'  # why the jumps were not looked for: the caller asked not to


class PostProcessingService(IApiPostProcessingService):
    def __init__(
        self,
        csv_reader: ICsvScanReader,
        step_writer: IStepWriter,
        scan_plan_reader: IScanPlanReader = NO_SCAN_PLAN,
        acquisition_provenance_reader: IAcquisitionProvenanceReader = NO_ACQUISITION_PROVENANCE,
    ):
        self._csv_reader = csv_reader
        self._step_writer = step_writer
        self._scan_plan_reader = scan_plan_reader  # NO_SCAN_PLAN: no description is read, every scan gets the square grid
        self._provenance_reader = acquisition_provenance_reader  # NO_ACQUISITION_PROVENANCE: the source is recorded by its hash alone

    @staticmethod
    def _rotation_angles(request: ProcessScanDTO):
        """The angles the frame is rotated by and where they come from: the acquisition's own, else the requested ones."""
        if request.applied_rotation_angles is not None:
            return tuple(request.applied_rotation_angles), 'acquisition_parameters'
        if request.parameters.rotation_angles is not None:
            return request.parameters.rotation_angles, 'request'
        return None, 'none'

    @staticmethod
    def _acquisition_rank(samples: ScanSamplesDTO, planned):
        """The acquisition number of each node of the grid, NaN where nothing was measured; None when not numbered."""
        if samples.acquisition_order is None:
            return None
        order = samples.acquisition_order[:, None]
        return build_scan_grid(samples.x, samples.y, order, ('acquisition_order',), planned)[0][:, :, 0]

    @staticmethod
    def _jump_compensation(scan: str, samples: ScanSamplesDTO, preprocessed, planned, params) -> JumpCompensation:
        """The reference of each point when the primary field jumped during the scan, or why the single one stays."""
        if params.compensate_jumps:
            rank = PostProcessingService._acquisition_rank(samples, planned)
            jumps = compensate_jumps(preprocessed, rank, params.border_width)
        else:
            jumps = JumpCompensation(JumpSettings(), DISABLED)
        logger.info(
            "pipeline.jumps scan=%s compensated=%s reason=%s empty_points=%s periods=%s",
            scan, len(jumps.jumps), jumps.reason, int(jumps.empty.sum()) if jumps.applied else 0,
            [(p.last_before, p.first_after, round(p.score, 1)) for p in jumps.detection.periods] if jumps.detection else [],
        )
        return jumps

    @staticmethod
    def _line_compensation(scan: str, samples: ScanSamplesDTO, subtracted, calibrated, planned, metadata,
                           params) -> LineCompensation:
        """Each line of scan set on its ends, in the sensor frame, or why the lines stay as they are."""
        if params.compensate_lines:
            rank = PostProcessingService._acquisition_rank(samples, planned)
            lines = compensate_lines(subtracted, calibrated, rank, metadata['x_coords'], metadata['y_coords'],
                                     params.line_end_points)
        else:
            lines = LineCompensation(params.line_end_points, DISABLED)
        logger.info(
            "pipeline.lines scan=%s applied=%s reason=%s end_points=%s lines=%s uncompensated=%s",
            scan, lines.applied, lines.reason, lines.end_points,
            lines.line_compensated.size if lines.applied else 0, list(lines.uncompensated_lines),
        )
        if lines.applied and lines.uncompensated_lines.size:
            logger.warning(
                "pipeline.lines_left_as_they_are scan=%s lines=%s reason=an end of the line has no valid point",
                scan, list(lines.uncompensated_lines),
            )
        return lines

    def process_scan(self, request: ProcessScanDTO) -> ProcessingSummaryDTO:
        params = request.parameters
        rotation_angles, rotation_source = self._rotation_angles(request)
        scan = os.path.splitext(os.path.basename(request.acquisition_file))[0]
        completed: List[str] = []
        step = 'load_csv'
        logger.info(
            "pipeline.started scan=%s csv=%s rotation_angles_deg=%s border_width=%s interpolation=%s",
            scan, request.csv_path, rotation_angles, params.border_width, not request.skip_interpolation,
        )
        logger.info("pipeline.rotation_source scan=%s source=%s angles_deg=%s", scan, rotation_source, rotation_angles)

        try:
            logger.debug("pipeline.step scan=%s step=%s", scan, step)
            samples = self._csv_reader.read(request.csv_path)
            provenance = self._provenance_reader.read(request.csv_path)
            source = SourceRecordDTO(
                csv_path=request.csv_path, sha256=samples.sha256,
                activity_id=provenance.activity_id if provenance else None,
                declared_sha256=provenance.declared_csv_sha256 if provenance else None,
            )
            self._step_writer.record_source(source)
            logger.info(
                "pipeline.source scan=%s csv=%s sha256=%s activity_id=%s declared_sha256=%s matches_declared=%s",
                scan, request.csv_path, source.sha256, source.activity_id, source.declared_sha256, source.matches_declared,
            )
            if source.matches_declared is False:
                logger.warning(
                    "pipeline.source_changed scan=%s csv=%s sha256=%s declared_sha256=%s "
                    "reason=the csv is not the file the acquisition hashed when it closed",
                    scan, request.csv_path, source.sha256, source.declared_sha256,
                )
            completed.append('load_csv')

            step = 'preprocess'
            logger.debug("pipeline.step scan=%s step=%s", scan, step)
            planned = self._scan_plan_reader.planned_grid(request.csv_path)
            preprocessed, metadata, origin = build_scan_grid(
                samples.x, samples.y, samples.values, samples.channel_names, planned
            )
            if origin is GridOrigin.POINTS_OFF_PLAN:
                logger.warning(
                    "pipeline.grid scan=%s origin=%s shape=%s reason=a measured point lies outside the planned grid "
                    "planned_x_points=%s planned_y_points=%s",
                    scan, origin.value, preprocessed.shape[:2], planned.x.points, planned.y.points,
                )
            else:
                logger.info("pipeline.grid scan=%s origin=%s shape=%s", scan, origin.value, preprocessed.shape[:2])
            self._step_writer.save_raw_scan(samples)  # once the points made a grid: a file that is not a scan leaves no raw group
            self._step_writer.save_step(PREPROCESSED, preprocessed, metadata)
            completed.append('preprocess')

            step = 'phase_calibration'
            logger.debug("pipeline.step scan=%s step=%s", scan, step)
            jumps = self._jump_compensation(scan, samples, preprocessed, planned, params)
            self._step_writer.save_jump_compensation(jump_compensation_record(jumps, metadata))
            if jumps.applied:
                method, width, points = ZONE_REFERENCE_METHOD, jumps.border_width, jumps.zone_points[jumps.main_zone]
                main_reference = jumps.zone_references[jumps.main_zone]
                angles, angle_sources = axis_angles(main_reference)
                phase_calibrated, primary_field = PrimaryFieldPhaseCalibrator.calibrate_point_by_point(
                    preprocessed, jumps.references)
            else:
                phase_calibrated, calibration = PrimaryFieldPhaseCalibrator(params.border_width).calibrate(preprocessed)
                method, width, points = BORDER_REFERENCE_METHOD, calibration.reference.width, calibration.reference.points
                angles, angle_sources = calibration.angles, calibration.angle_sources
            reference = {'reference_method': method, 'border_width': width, 'border_points': points}
            logger.info(
                "pipeline.reference scan=%s method=%s border_width=%s border_width_asked=%s points=%s angles_rad=%s angle_sources=%s",
                scan, method, width, params.border_width, points, angles, angle_sources,
            )
            phase_metadata = {'phase_angles': angles, 'phase_angle_sources': angle_sources, **reference}
            self._step_writer.save_step(PHASE_CALIBRATED, phase_calibrated, phase_metadata)
            completed.append('phase_calibration')

            step = 'amplitude_subtraction'
            logger.debug("pipeline.step scan=%s step=%s", scan, step)
            if jumps.applied:
                amplitude_subtracted = phase_calibrated - primary_field
                mean_amplitudes = turned(main_reference, angles)
            else:
                amplitude_subtractor = PrimaryFieldAmplitudeSubtractor(params.border_width)
                amplitude_subtracted, mean_amplitudes = amplitude_subtractor.subtract_primary_field(phase_calibrated)
            amp_metadata = {'mean_amplitudes': mean_amplitudes.tolist(), **reference}
            self._step_writer.save_step(AMPLITUDE_SUBTRACTED, amplitude_subtracted, amp_metadata)
            completed.append('amplitude_subtraction')

            step = 'line_compensation'
            logger.debug("pipeline.step scan=%s step=%s", scan, step)
            lines = self._line_compensation(scan, samples, amplitude_subtracted, phase_calibrated, planned, metadata,
                                            params)
            self._step_writer.save_line_compensation(line_compensation_record(lines))
            sensor_frame = amplitude_subtracted
            if lines.applied:
                sensor_frame = lines.compensated
                line_metadata = {
                    'end_points': lines.end_points, 'frame': 'sensor', 'lines': int(lines.line_compensated.size),
                    'compensated_lines': int(lines.line_compensated.sum()), **reference,
                }
                self._step_writer.save_step(LINE_COMPENSATED, sensor_frame, line_metadata)
                completed.append('line_compensation')

            if rotation_angles is not None:
                step = 'frame_rotation'
                logger.debug("pipeline.step scan=%s step=%s rotation_angles_deg=%s", scan, step, rotation_angles)
                rotated, rot_metadata = SensorToEFSourcesFrameRotator().rotate(sensor_frame, rotation_angles)
                self._step_writer.save_step(ROTATED_FRAME, rotated, rot_metadata)
                completed.append('frame_rotation')
            else:
                logger.warning("pipeline.frame_rotation_skipped scan=%s reason=no_rotation_angles", scan)
                rotated = sensor_frame

            if not request.skip_interpolation:
                step = 'interpolation'
                logger.debug("pipeline.step scan=%s step=%s", scan, step)
                interpolator = DataInterpolator(
                    target_grid_size=params.target_grid_size,
                    interpolation_method=params.interpolation_method,
                )
                interpolated, interp_metadata = interpolator.interpolate(rotated, metadata['extent'])
                if rotation_angles is not None:
                    interp_metadata['rotation_angles'] = rotation_angles
                self._step_writer.save_step(INTERPOLATED, interpolated, interp_metadata)
                if jumps.applied:
                    filled = filled_points(jumps.empty, interpolated)
                    self._step_writer.save_filled_points(INTERPOLATED, filled)
                    logger.info("pipeline.filled_points scan=%s step=%s points=%s", scan, step, int(filled.sum()))
                completed.append('interpolation')
            else:
                logger.info("pipeline.interpolation_skipped scan=%s reason=requested", scan)

            logger.info("pipeline.finished scan=%s steps=%s output=%s", scan, completed, request.acquisition_file)
            return ProcessingSummaryDTO(
                steps_completed=tuple(completed),
                errors=(),
                success=True,
                output_file=str(request.acquisition_file),
                processing_history=tuple(self._step_writer.processing_history()),
            )
        except Exception as e:
            logger.error("pipeline.failed scan=%s step=%s error_type=%s error=%s", scan, step, type(e).__name__, e)
            e.processing_step = step  # the caller reads which step failed without the exception changing type
            raise
