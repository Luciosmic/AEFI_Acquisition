"""Le double d'excitation tient le port IExcitationPort et garde en mémoire la dernière excitation appliquée."""
from application.shared.excitation_configuration_service.ports.i_excitation_port import IExcitationPort
from domain.shared_kernel.excitation.value_objects.excitation_level import ExcitationLevel
from domain.shared_kernel.excitation.value_objects.excitation_parameters import ExcitationParameters
from infrastructure.hardware.ad9106.adapter_excitation_configuration_ad9106.fake.fake_adapter_excitation_configuration_ad9106 import (
    MockExcitationPort,
)


def test_le_double_tient_le_port_et_retient_la_derniere_excitation() -> None:
    port = MockExcitationPort()
    params = ExcitationParameters.off()
    port.apply_excitation(params)
    assert isinstance(port, IExcitationPort)
    assert port.last_parameters == params


def test_le_gain_sans_excitation_appliquee_ne_change_rien_puis_remplace_les_niveaux() -> None:
    port = MockExcitationPort()
    port.set_gain(10.0, 20.0)
    assert port.last_parameters is None
    port.apply_excitation(ExcitationParameters.off())
    port.set_gain(10.0, 20.0)
    assert port.last_parameters.level_s1_s2 == ExcitationLevel(10.0)  # type: ignore[attr-defined]
    assert port.last_parameters.level_s3_s4 == ExcitationLevel(20.0)  # type: ignore[attr-defined]


def test_le_lien_des_deux_generateurs_se_retient() -> None:
    port = MockExcitationPort()
    port.set_link_dds1_dds2(False)
    assert port.linked is False


def test_le_double_rend_le_niveau_applique_comme_le_reel() -> None:
    """Comme l'AD9106, le double ne garde que les multiples de 16 du code de gain : 20 % -> 1097 -> 1088."""
    from domain.shared_kernel.excitation.value_objects.excitation_mode import ExcitationMode

    applied = MockExcitationPort().apply_excitation(
        ExcitationParameters(ExcitationMode.X_DIR, ExcitationLevel(20.0), ExcitationLevel(100.0), 1000.0)
    )
    assert (applied.gain_code_s1_s2, applied.gain_code_s3_s4) == (1088, 5488)
    assert abs(applied.level_s1_s2_percent - 1088 / 5488 * 100) < 1e-9
    assert applied.level_s3_s4_percent == 100.0  # 5488 is the full scale: 100 % is applied exactly
