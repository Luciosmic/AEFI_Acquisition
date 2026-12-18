"""
Frequency Sweep Panel

See frequency_sweep_panel_intention.md. Display only: amplitudes and phases
come computed in the view models; the fields are handed to the presenter as-is.
"""

import re
from typing import Optional, Tuple

from PySide6.QtCore import QRegularExpression, Signal
from PySide6.QtGui import QRegularExpressionValidator
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure

from interface.widgets.lift_off_input.lift_off_input import LIFT_OFF_LABEL, LiftOffInput
from interface.widgets.measured_object_selector.measured_object_selector import MeasuredObjectSelector
from interface.widgets.operator_selector.operator_selector import OperatorSelector

_FG = "#DDDDDD"
_BG = "#1E1E1E"
_MUTED = "color: #888; font-style: italic;"
_ERROR = "color: #c62828;"
_AXIS_COLORS = ("#4FC3F7", "#81C784", "#FFB74D")
_EXPLANATION = (
    "Balaye la fréquence d'excitation, avec le mode et les niveaux du panneau Excitation, et enregistre "
    "la réponse I/Q moyenne par axe à chaque fréquence. Rôle « Référence instrument » : table en position "
    "basse, sans objet. Rôle « Fond » : table à la hauteur de travail, support de l'objet en place, sans objet. "
    "Rôle « Mesure objet » : même hauteur de table que le fond, objet posé sur son support. Excitation et flux "
    "d'acquisition sont verrouillés pendant le balayage ; la fréquence de l'opérateur est rétablie à la fin. "
    "Le dernier balayage terminé, quel que soit son rôle, peut servir de référence : le tracé des balayages "
    "suivants lui est alors rapporté, en % en phase et en quadrature par axe."
)
REFERENCE_TOOLTIP = (
    "Le dernier balayage terminé devient la référence active :\n"
    "- soustraite aux scans suivants (voies « utiles »), à leur fréquence et leur niveau ;\n"
    "- le tracé des balayages suivants lui est rapporté : (S_mesure / S_référence − 1) en %, par axe,\n"
    "  en phase avec la référence en haut, en quadrature en bas. Un axe faible dans la référence n'est pas tracé.\n"
    "S'applique au même mode et aux niveaux dans le même rapport ; sinon la raison s'affiche."
)
TABLE_HEIGHT_TOOLTIP = (
    "Hauteur de la table, en mm, lue sur le panneau de commande de la table.\n"
    "Un fond ne se réutilise qu'à hauteur égale : la saisie est obligatoire."
)
GRID_PER_DECADE = "per_decade"
GRID_LIST = "list"
POINTS_PER_DECADE_TOOLTIP = (
    "Fréquences 10^(k/n) Hz entre les bornes : avec 10 par décade, 100 ; 125,9 ; 158,5 ; … ; 1000 ; …\n"
    "Ancrées sur les décades : deux balayages de même densité ont les mêmes fréquences, quelles que soient\n"
    "les bornes. Une borne hors de la décade n'est pas balayée : le premier point est celui qui la suit."
)
FREQUENCY_LIST_TOOLTIP = (
    "Fréquences en Hz, séparées par des espaces ou des « ; » (virgule ou point décimal, 5e3 accepté).\n"
    "Balayées par ordre croissant ; un doublon est refusé."
)


def parse_frequency_list(text: str) -> Tuple[float, ...]:
    """The frequencies typed by the operator, in Hz, in the order typed.
    ValueError (French message) on an empty list or a token that is not a number."""
    tokens = [token for token in re.split(r"[;\s]+", text.strip()) if token]
    if not tokens:
        raise ValueError("liste de fréquences vide")
    frequencies = []
    for token in tokens:
        try:
            frequencies.append(float(token.replace(",", ".")))
        except ValueError:
            raise ValueError(f"« {token} » n'est pas une fréquence") from None
    return tuple(frequencies)


class FrequencySweepPanel(QWidget):
    start_requested = Signal(object)  # dict of the request fields
    stop_requested = Signal()
    use_reference_requested = Signal()
    stop_reference_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)

        explanation = QLabel(_EXPLANATION)
        explanation.setWordWrap(True)
        explanation.setStyleSheet(_MUTED)
        layout.addWidget(explanation)

        form = QFormLayout()
        self.combo_role = QComboBox()
        self.combo_role.currentIndexChanged.connect(self._on_role_changed)
        form.addRow("Rôle :", self.combo_role)
        # Object measurement only: the object (registry, wired to MeasuredObjectPresenter) and its lift-off.
        self.measured_object_selector = MeasuredObjectSelector()
        form.addRow("Objet mesuré :", self.measured_object_selector)
        self.input_lift_off = LiftOffInput()
        form.addRow(LIFT_OFF_LABEL, self.input_lift_off)
        self.input_table_height = QLineEdit()
        self.input_table_height.setPlaceholderText("mm")
        self.input_table_height.setToolTip(TABLE_HEIGHT_TOOLTIP)
        self.input_table_height.setValidator(
            QRegularExpressionValidator(QRegularExpression(r"^-?\d{0,4}([.,]\d{0,3})?$"), self)
        )
        form.addRow("Hauteur de la table (mm) :", self.input_table_height)
        self.combo_grid = QComboBox()
        self.combo_grid.addItem("Logarithmique, points par décade", GRID_PER_DECADE)
        self.combo_grid.addItem("Liste de fréquences", GRID_LIST)
        self.combo_grid.currentIndexChanged.connect(self._update_enabled)
        form.addRow("Grille :", self.combo_grid)
        self.spin_start_hz = self._frequency_spin()
        form.addRow("Fréquence de début (Hz) :", self.spin_start_hz)
        self.spin_stop_hz = self._frequency_spin()
        form.addRow("Fréquence de fin (Hz) :", self.spin_stop_hz)
        self.spin_points_per_decade = QSpinBox()
        self.spin_points_per_decade.setRange(1, 1000)
        self.spin_points_per_decade.setToolTip(POINTS_PER_DECADE_TOOLTIP)
        form.addRow("Points par décade :", self.spin_points_per_decade)
        self.input_frequency_list = QLineEdit()
        self.input_frequency_list.setPlaceholderText("ex. 100 250 1000 5e3")
        self.input_frequency_list.setToolTip(FREQUENCY_LIST_TOOLTIP)
        self.input_frequency_list.textChanged.connect(self._on_frequency_list_changed)
        form.addRow("Fréquences (Hz) :", self.input_frequency_list)
        self.lbl_frequency_list = QLabel()
        self.lbl_frequency_list.setWordWrap(True)
        self.lbl_frequency_list.setStyleSheet(_MUTED)
        form.addRow("", self.lbl_frequency_list)
        self.spin_samples = QSpinBox()
        self.spin_samples.setRange(3, 100000)
        form.addRow("Échantillons par fréquence :", self.spin_samples)
        self.operator_selector = OperatorSelector()  # registry, wired to OperatorPresenter
        form.addRow("Opérateur :", self.operator_selector)
        layout.addLayout(form)

        buttons = QHBoxLayout()
        self.btn_start = QPushButton("Lancer le balayage")
        self.btn_start.clicked.connect(self._on_start_clicked)
        self.btn_stop = QPushButton("Arrêter")
        self.btn_stop.setEnabled(False)
        self.btn_stop.clicked.connect(self.stop_requested.emit)
        buttons.addWidget(self.btn_start)
        buttons.addWidget(self.btn_stop)
        layout.addLayout(buttons)

        self.lbl_status = QLabel()
        self.lbl_status.setWordWrap(True)
        layout.addWidget(self.lbl_status)

        # Reference (last completed sweep, any role): subtracted from the next scans (useful_* channels
        # of the scan display) and the one the next sweeps are plotted against.
        reference_row = QHBoxLayout()
        self.lbl_reference = QLabel()
        self.lbl_reference.setWordWrap(True)
        self.lbl_reference.setStyleSheet(_MUTED)
        self.btn_use_reference = QPushButton("Utiliser comme référence")
        self.btn_use_reference.setToolTip(REFERENCE_TOOLTIP)
        self.btn_use_reference.setEnabled(False)
        self.btn_use_reference.clicked.connect(self.use_reference_requested.emit)
        self.btn_stop_reference = QPushButton("Ne plus utiliser")
        self.btn_stop_reference.setToolTip("Les scans suivants ne soustraient plus rien ; les balayages suivants sont tracés bruts.")
        self.btn_stop_reference.setEnabled(False)
        self.btn_stop_reference.clicked.connect(self.stop_reference_requested.emit)
        reference_row.addWidget(QLabel("Référence (scans et tracé) :"))
        reference_row.addWidget(self.lbl_reference, 1)
        reference_row.addWidget(self.btn_use_reference)
        reference_row.addWidget(self.btn_stop_reference)
        layout.addLayout(reference_row)

        self.figure = Figure(facecolor=_BG, figsize=(6, 4))
        self.canvas = FigureCanvasQTAgg(self.figure)
        self.canvas.setMinimumHeight(320)
        layout.addWidget(self.canvas, 1)

        self._points = []
        self._plot_pending = True
        self._running = False
        self._on_role_changed()

    @staticmethod
    def _frequency_spin() -> QDoubleSpinBox:
        spin = QDoubleSpinBox()
        spin.setRange(0.001, 8_000_000.0)
        spin.setDecimals(3)
        return spin

    def _table_height_mm(self) -> Optional[float]:
        text = self.input_table_height.text().strip().replace(",", ".")
        if text in ("", ".", "-", "-."):
            return None
        return float(text)

    def _measures_an_object(self) -> bool:
        return self.combo_role.currentData() == "object_measurement"

    def _uses_a_list(self) -> bool:
        return self.combo_grid.currentData() == GRID_LIST

    def _on_role_changed(self, *_args: object) -> None:
        self._update_enabled()

    def _update_enabled(self, *_args: object) -> None:
        """Object fields for the object role only, grid fields for the chosen grid only; nothing while running."""
        idle = not getattr(self, "_running", False)
        object_enabled = self._measures_an_object() and idle
        self.measured_object_selector.setEnabled(object_enabled)
        self.input_lift_off.setEnabled(object_enabled)
        for widget in (self.spin_start_hz, self.spin_stop_hz, self.spin_points_per_decade):
            widget.setEnabled(idle and not self._uses_a_list())
        for widget in (self.input_frequency_list, self.lbl_frequency_list):
            widget.setEnabled(idle and self._uses_a_list())

    def _on_frequency_list_changed(self, text: str) -> None:
        """What will be read from the list, so a comma typed as a separator shows before the launch."""
        if not text.strip():
            self.lbl_frequency_list.setText("")
            return
        try:
            frequencies = parse_frequency_list(text)
        except ValueError as error:
            self.lbl_frequency_list.setText(f"Erreur : {error}")
            return
        values = " ; ".join(f"{f:g}" for f in frequencies)
        self.lbl_frequency_list.setText(f"{len(frequencies)} fréquences lues : {values} Hz")

    def _on_start_clicked(self) -> None:
        frequency_list_hz = None
        if self._uses_a_list():
            try:
                frequency_list_hz = parse_frequency_list(self.input_frequency_list.text())
            except ValueError as error:
                self.set_status_message(f"Erreur : {error}")
                return
        operator = self.operator_selector.current_operator()
        measured_object = self.measured_object_selector.current_measured_object() if self._measures_an_object() else None
        self.start_requested.emit({
            "role": self.combo_role.currentData(),
            "start_hz": self.spin_start_hz.value(),
            "stop_hz": self.spin_stop_hz.value(),
            "points_per_decade": self.spin_points_per_decade.value(),
            "frequency_list_hz": frequency_list_hz,
            "samples_per_frequency": self.spin_samples.value(),
            "table_height_mm": self._table_height_mm(),
            "operator_name": operator.name if operator else "",
            "operator_id": operator.operator_id if operator else "",
            "measured_object_name": measured_object.name if measured_object else "",
            "measured_object_id": measured_object.measured_object_id if measured_object else "",
            "lift_off_mm": self.input_lift_off.lift_off_mm() if self._measures_an_object() else None,
        })

    # -- presenter slots ----------------------------------------------------------

    def set_request_defaults(self, request, role_labels) -> None:
        self.combo_role.clear()
        for role, label in role_labels:
            self.combo_role.addItem(label, role)
        self.combo_role.setCurrentIndex(max(0, self.combo_role.findData(request.role)))
        self.spin_start_hz.setValue(request.start_hz)
        self.spin_stop_hz.setValue(request.stop_hz)
        self.spin_points_per_decade.setValue(request.points_per_decade)
        self.spin_samples.setValue(request.samples_per_frequency)

    def set_running(self, running: bool) -> None:
        for widget in (
            self.btn_start, self.combo_role, self.combo_grid, self.input_table_height, self.spin_samples,
            self.operator_selector,
        ):
            widget.setEnabled(not running)
        self.btn_stop.setEnabled(running)
        self._running = running
        self._update_enabled()
        if running:
            self._points = []
            self._draw()

    def set_status_message(self, message: str) -> None:
        self.lbl_status.setStyleSheet(_ERROR if message.startswith("Erreur") else _MUTED)
        self.lbl_status.setText(message)

    def set_instrument_reference(self, view) -> None:
        """`view`: InstrumentReferenceViewModel (text, can_use, can_stop)."""
        self.lbl_reference.setText(view.text)
        self.btn_use_reference.setEnabled(view.can_use)
        self.btn_stop_reference.setEnabled(view.can_stop)

    def add_point(self, point) -> None:
        self._points.append(point)
        self._draw()

    # -- plot ---------------------------------------------------------------------

    def _draw(self) -> None:
        # matplotlib draws hidden canvases too: a panel not shown yet is plotted at its first show.
        self._plot_pending = True
        if self.isVisible():
            self._plot()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if self._plot_pending:
            self._plot()

    def _plot(self) -> None:
        """Raw amplitude and phase per axis, or — when the sweep is related to the
        active reference — the change in phase with it and in quadrature, in %."""
        self._plot_pending = False
        self.figure.clear()
        top_ax = self.figure.add_subplot(211, facecolor=_BG)
        bottom_ax = self.figure.add_subplot(212, facecolor=_BG, sharex=top_ax)
        frequencies = [p.frequency_hz for p in self._points]
        relative = any(p.is_relative for p in self._points)
        for axis_index, (name, color) in enumerate(zip(("X", "Y", "Z"), _AXIS_COLORS)):
            if relative:
                top = [_value(p.in_phase_percent, axis_index) for p in self._points]
                bottom = [_value(p.quadrature_percent, axis_index) for p in self._points]
                if all(v != v for v in top):  # weak in the reference: a ratio to it means nothing
                    continue
            else:
                top = [p.amplitude_v[axis_index] for p in self._points]
                bottom = [p.phase_deg[axis_index] for p in self._points]
            top_ax.plot(frequencies, top, "o-", color=color, markersize=3, label=name)
            bottom_ax.plot(frequencies, bottom, "o-", color=color, markersize=3, label=name)
        if relative:
            top_ax.set_ylabel("en phase avec la référence (%)", color=_FG, fontsize=8)
            bottom_ax.set_ylabel("quadrature (%)", color=_FG, fontsize=8)
        else:
            top_ax.set_ylabel("amplitude (V)", color=_FG, fontsize=8)
            bottom_ax.set_ylabel("phase (°)", color=_FG, fontsize=8)
        bottom_ax.set_xlabel("fréquence (Hz)", color=_FG, fontsize=8)
        for ax in (top_ax, bottom_ax):
            ax.set_xscale("log")
            ax.tick_params(colors=_FG, labelsize=7)
            ax.grid(True, linestyle=":", color="#333333")
        if top_ax.get_lines():
            top_ax.legend(fontsize=7, facecolor=_BG, labelcolor=_FG)
        self.figure.tight_layout()
        self.canvas.draw_idle()


def _value(values, axis_index: int) -> float:
    """One axis of a per-axis tuple, NaN (a gap in the line) when absent."""
    if values is None or values[axis_index] is None:
        return float("nan")
    return values[axis_index]
