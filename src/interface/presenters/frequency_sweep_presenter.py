"""
Frequency Sweep Presenter

Bridges FrequencySweepService and the Frequency Sweep panel (see
frequency_sweep_presenter_intention.md). Output port of the sweep: called
from its background task, it only emits signals (queued to the GUI thread by Qt).
"""

import logging
import math
from dataclasses import dataclass, replace
from typing import Optional, Tuple

from PySide6.QtCore import QObject, Signal, Slot

from application.frequency_sweep.frequency_sweep_service.dtos.frequency_sweep_dtos import (
    ROLE_LABELS,
    FrequencyPointDTO,
    FrequencySweepRequestDTO,
    FrequencySweepResultDTO,
    InstrumentReferenceStateDTO,
)
from application.frequency_sweep.frequency_sweep_service.i_api_frequency_sweep_service import IApiFrequencySweepService
from application.frequency_sweep.frequency_sweep_service.ports.i_frequency_sweep_output_port import IFrequencySweepOutputPort
from interface.qt_abc import QABCMeta

logger = logging.getLogger(__name__)

AXES = ("X", "Y", "Z")
_STATUS_LABELS = {"completed": "terminé", "cancelled": "arrêté avant la fin"}


@dataclass(frozen=True)
class FrequencyPointViewModel:
    """One frequency as plotted: amplitude √(I²+Q²) in V and phase atan2(Q, I)
    in degrees, per axis X, Y, Z."""

    frequency_hz: float
    amplitude_v: Tuple[float, float, float]
    phase_deg: Tuple[float, float, float]
    # Against the active reference, per axis, in %: real part (in phase with the reference) and
    # imaginary part (quadrature) of S_measured / S_reference - 1; None for an axis weak in the
    # reference. None as a whole: no reference applies, the raw amplitude and phase are plotted.
    in_phase_percent: Optional[Tuple[Optional[float], Optional[float], Optional[float]]] = None
    quadrature_percent: Optional[Tuple[Optional[float], Optional[float], Optional[float]]] = None

    @property
    def is_relative(self) -> bool:
        """Plot this point against the reference (in %) rather than raw."""
        return self.in_phase_percent is not None


def to_view_model(point: FrequencyPointDTO) -> FrequencyPointViewModel:
    in_phase, quadrature = point.mean_v[:3], point.mean_v[3:]
    return FrequencyPointViewModel(
        frequency_hz=point.frequency_hz,
        amplitude_v=tuple(math.hypot(i, q) for i, q in zip(in_phase, quadrature)),
        phase_deg=tuple(math.degrees(math.atan2(q, i)) for i, q in zip(in_phase, quadrature)),
        in_phase_percent=_percent(point.relative_to_reference, 0),
        quadrature_percent=_percent(point.relative_to_reference, 1),
    )


def _percent(relative, part: int):
    """One part (0: real, 1: imaginary) of the per-axis relative change, in %."""
    if relative is None:
        return None
    return tuple(None if axis is None else 100.0 * axis[part] for axis in relative)


@dataclass(frozen=True)
class InstrumentReferenceViewModel:
    """The reference for the scans, as the panel shows it: one line of text,
    and which of the two buttons is available."""

    text: str
    can_use: bool
    can_stop: bool


def to_reference_view_model(state: InstrumentReferenceStateDTO) -> InstrumentReferenceViewModel:
    if state.active_reference is not None:
        text = f"Soustraite aux scans suivants, tracé des balayages rapporté à elle : {state.active_reference}"
    elif state.last_reference is not None:
        text = f"Disponible, non utilisée : {state.last_reference}"
    else:
        text = "Aucune : un balayage mené jusqu'au bout (référence instrument, fond ou mesure objet) sera proposé."
    can_use = state.last_reference is not None and state.last_reference != state.active_reference
    return InstrumentReferenceViewModel(text=text, can_use=can_use, can_stop=state.active_reference is not None)


def unwrap_deg(phase_deg: float, previous_deg: float) -> float:
    """`phase_deg` shifted by the multiple of 360° that puts it within 180° of
    `previous_deg`: atan2 folds the phase into ]-180°, 180°], so a phase near
    ±180° would otherwise jump by 360° from one frequency to the next."""
    return phase_deg + 360.0 * round((previous_deg - phase_deg) / 360.0)


class FrequencySweepPresenter(QObject, IFrequencySweepOutputPort, metaclass=QABCMeta):
    running_changed = Signal(bool)  # True while the sweep runs
    request_defaults = Signal(object, object)  # FrequencySweepRequestDTO, role labels ((id, label), ...)
    status_message = Signal(str)
    point_measured = Signal(object)  # FrequencyPointViewModel
    instrument_reference_changed = Signal(object)  # InstrumentReferenceViewModel

    def __init__(self, service: IApiFrequencySweepService):
        super().__init__()
        self._service = service
        self._last_phase_deg: Optional[Tuple[float, float, float]] = None  # unwrapped, per axis
        service.set_output_port(self)

    def refresh_state(self) -> None:
        """Pre-fill the panel with the default request (one source: the DTO)."""
        self.request_defaults.emit(FrequencySweepRequestDTO(), ROLE_LABELS)
        self.present_instrument_reference_state(self._service.get_instrument_reference_state())

    @Slot()
    def on_use_reference_requested(self) -> None:
        self._service.use_last_instrument_reference_for_scans()

    @Slot()
    def on_stop_reference_requested(self) -> None:
        self._service.stop_using_instrument_reference_for_scans()

    def present_instrument_reference_state(self, state: InstrumentReferenceStateDTO) -> None:
        self.instrument_reference_changed.emit(to_reference_view_model(state))

    @Slot(object)
    def on_start_requested(self, parameters: dict) -> None:
        """`parameters`: the panel's fields (role, start_hz, stop_hz,
        points_per_decade, frequency_list_hz, samples_per_frequency, table_height_mm, operator_name,
        operator_id)."""
        self.running_changed.emit(True)
        self._last_phase_deg = None  # a new sweep starts its own unwrapping
        self.status_message.emit("Balayage lancé…")
        self._service.start_sweep(FrequencySweepRequestDTO(**parameters))

    @Slot()
    def on_stop_requested(self) -> None:
        self.status_message.emit("Arrêt demandé : fin après la fréquence en cours…")
        self._service.stop_sweep()

    # -- IFrequencySweepOutputPort (Service -> Presenter) -------------------------

    def present_frequency_sweep_step(self, message: str) -> None:
        self.status_message.emit(message)

    def present_frequency_point_measured(self, point: FrequencyPointDTO) -> None:
        view = to_view_model(point)
        if self._last_phase_deg is not None:
            view = replace(view, phase_deg=tuple(
                unwrap_deg(phase, previous) for phase, previous in zip(view.phase_deg, self._last_phase_deg)
            ))
        self._last_phase_deg = view.phase_deg
        self.point_measured.emit(view)

    def present_frequency_sweep_ended(self, result: FrequencySweepResultDTO) -> None:
        exported = f"exporté dans {result.export_path}" if result.export_path else "EXPORT ÉCHOUÉ (voir les logs)"
        status = _STATUS_LABELS.get(result.status, result.status)
        note = f" — {result.reference_note}" if result.reference_note else ""
        self.status_message.emit(f"Balayage {status} ({len(result.points)} fréquences) — {exported}{note}")
        self._last_phase_deg = None
        self.running_changed.emit(False)

    def present_frequency_sweep_failed(self, reason: str) -> None:
        self.status_message.emit(f"Erreur: balayage en fréquence — {reason}")
        self._last_phase_deg = None
        self.running_changed.emit(False)
