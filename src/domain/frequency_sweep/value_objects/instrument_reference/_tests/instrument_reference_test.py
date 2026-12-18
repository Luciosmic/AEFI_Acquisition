import math

import pytest

from domain.frequency_sweep.errors.instrument_reference_not_applicable_error import InstrumentReferenceNotApplicableError
from domain.frequency_sweep.value_objects.instrument_reference.instrument_reference import CHANNELS, InstrumentReference
from domain.shared_kernel.excitation.value_objects.excitation_mode import ExcitationMode


def _reference(**overrides) -> InstrumentReference:
    fields = dict(
        sweep_id="ref-1",
        mode=ExcitationMode.Y_DIR,
        applied_level_s1_s2_percent=2.0,
        applied_level_s3_s4_percent=2.0,
        frequencies_hz=(1000.0, 10000.0),
        values_v=((0.1, 0.2, 0.3, 0.4, 0.5, 0.6), (1.1, 1.2, 1.3, 1.4, 1.5, 1.6)),
    )
    fields.update(overrides)
    return InstrumentReference(**fields)


def test_a_une_frequence_de_la_grille_rend_la_valeur_mesuree() -> None:
    expected = _reference().expected_at(10000.0, ExcitationMode.Y_DIR, 2.0, 2.0)
    assert expected == pytest.approx(dict(zip(CHANNELS, (1.1, 1.2, 1.3, 1.4, 1.5, 1.6))))


def test_entre_deux_frequences_interpole_lineairement_en_log_de_f() -> None:
    middle = math.sqrt(1000.0 * 10000.0)  # milieu en log
    expected = _reference().expected_at(middle, ExcitationMode.Y_DIR, 2.0, 2.0)
    assert expected["x_in_phase"] == pytest.approx(0.6)
    assert expected["z_quadrature"] == pytest.approx(1.1)


def test_le_signal_suit_le_niveau_applique() -> None:
    expected = _reference().expected_at(1000.0, ExcitationMode.Y_DIR, 6.0, 6.0)
    assert expected["x_in_phase"] == pytest.approx(0.3)


def test_signal_utile_est_la_mesure_moins_la_reference() -> None:
    measured = {channel: 1.0 for channel in CHANNELS}
    useful = _reference().useful_signal(measured, 1000.0, ExcitationMode.Y_DIR, 2.0, 2.0)
    assert useful["x_in_phase"] == pytest.approx(0.9)
    assert useful["z_quadrature"] == pytest.approx(0.4)


@pytest.mark.parametrize("frequency_hz", [999.0, 10001.0])
def test_refuse_hors_de_la_plage_mesuree(frequency_hz: float) -> None:
    with pytest.raises(InstrumentReferenceNotApplicableError, match="plage"):
        _reference().expected_at(frequency_hz, ExcitationMode.Y_DIR, 2.0, 2.0)


def test_refuse_un_autre_mode() -> None:
    with pytest.raises(InstrumentReferenceNotApplicableError, match="mode"):
        _reference().expected_at(1000.0, ExcitationMode.X_DIR, 2.0, 2.0)


def test_refuse_des_niveaux_qui_ne_sont_pas_dans_le_meme_rapport() -> None:
    with pytest.raises(InstrumentReferenceNotApplicableError, match="niveaux"):
        _reference().expected_at(1000.0, ExcitationMode.Y_DIR, 2.0, 4.0)


def test_une_paire_eteinte_dans_la_reference_doit_l_etre_dans_le_scan() -> None:
    reference = _reference(applied_level_s3_s4_percent=0.0)
    assert reference.expected_at(1000.0, ExcitationMode.Y_DIR, 4.0, 0.0)["x_in_phase"] == pytest.approx(0.2)
    with pytest.raises(InstrumentReferenceNotApplicableError, match="niveaux"):
        reference.expected_at(1000.0, ExcitationMode.Y_DIR, 4.0, 1.0)


def test_refuse_une_excitation_eteinte() -> None:
    with pytest.raises(InstrumentReferenceNotApplicableError, match="éteinte"):
        _reference().expected_at(1000.0, ExcitationMode.Y_DIR, 0.0, 0.0)


def test_refuse_une_construction_incoherente() -> None:
    with pytest.raises(ValueError):
        _reference(frequencies_hz=(), values_v=())
    with pytest.raises(ValueError):
        _reference(frequencies_hz=(10000.0, 1000.0))
    with pytest.raises(ValueError):
        _reference(values_v=((0.1,) * 6,))
    with pytest.raises(ValueError):
        _reference(applied_level_s1_s2_percent=0.0, applied_level_s3_s4_percent=0.0)


def test_description_lisible() -> None:
    text = _reference().describe()
    assert "Y_DIR" in text and "1 kHz" in text and "10 kHz" in text


def test_description_dit_le_role_et_la_hauteur_de_table() -> None:
    text = _reference(sweep_id="f6abab00-1234", role="background", table_height_mm=982.0).describe()
    assert text.startswith("fond f6abab00, table 982 mm — Y_DIR")
    assert _reference().describe().startswith("référence instrument ref-1 — Y_DIR")


def _x_dir_reference() -> InstrumentReference:
    """X fort, Y faible (2 % de X), Z moyen ; même réponse aux deux fréquences."""
    values = (1.0, 0.02, 0.0, 0.0, 0.0, 0.5)  # x = 1, y = 0,02, z = 0,5j
    return _reference(mode=ExcitationMode.X_DIR, values_v=(values, values))


def test_variation_relative_par_axe_en_phase_et_en_quadrature() -> None:
    # x : 1,1 + 0,1j rapporté à 1 → +10 % en phase, +10 % en quadrature ; z : 0,5j → 0,55j, +10 % en phase.
    measured = dict(zip(CHANNELS, (1.1, 0.5, 0.0, 0.1, 0.0, 0.55)))
    change = _x_dir_reference().relative_change(measured, 1000.0, ExcitationMode.X_DIR, 2.0, 2.0)
    assert change["x"] == pytest.approx((0.1, 0.1))
    assert change["z"] == pytest.approx((0.1, 0.0))


def test_un_axe_faible_dans_la_reference_n_a_pas_de_variation_relative() -> None:
    measured = dict(zip(CHANNELS, (1.0, 0.5, 0.0, 0.0, 0.0, 0.5)))
    change = _x_dir_reference().relative_change(measured, 1000.0, ExcitationMode.X_DIR, 2.0, 2.0)
    assert change["y"] is None
    assert change["x"] == pytest.approx((0.0, 0.0))


def test_la_variation_relative_tient_compte_du_niveau_applique() -> None:
    measured = dict(zip(CHANNELS, (2.0, 0.04, 0.0, 0.0, 0.0, 1.0)))  # niveau double : réponse double
    change = _x_dir_reference().relative_change(measured, 1000.0, ExcitationMode.X_DIR, 4.0, 4.0)
    assert change["x"] == pytest.approx((0.0, 0.0))


def test_la_variation_relative_refuse_un_autre_mode() -> None:
    measured = dict(zip(CHANNELS, (1.0,) * 6))
    with pytest.raises(InstrumentReferenceNotApplicableError, match="mode"):
        _x_dir_reference().relative_change(measured, 1000.0, ExcitationMode.Y_DIR, 2.0, 2.0)


def test_hauteur_de_table_differente_dite_en_clair() -> None:
    reference = _reference(table_height_mm=600.0)
    assert reference.table_height_mismatch(982.0) == "référence à 600 mm, mesure à 982 mm"
    assert reference.table_height_mismatch(600.5) is None
    assert _reference().table_height_mismatch(982.0) is None  # hauteur de la référence inconnue
