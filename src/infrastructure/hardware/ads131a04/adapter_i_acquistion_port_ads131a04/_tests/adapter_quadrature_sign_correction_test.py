"""ADS131A04Adapter: the quadrature sign correction is applied once, where raw codes become volts."""
from datetime import datetime

import pytest

from application.shared.ports.i_quadrature_sign_correction_port import IQuadratureSignCorrectionPort
from infrastructure.hardware.ads131a04.adapter_i_acquistion_port_ads131a04.adapter_i_acquistion_port_ads131a04 import (
    ADS131A04Adapter,
)

CONFIG = {
    "adc": {
        "channels": {str(ch): {"gain": 1} for ch in range(1, 7)},
        "oversampling_ratio": 4096,
        "reference_voltage": 2.5,
    }
}
RAW = "1000\t2000\t3000\t4000\t5000\t6000\t0\t0"  # 8 channels, the first 6 used


def _adapter():
    adapter = ADS131A04Adapter(serial_communicator=None, n_avg_reader=lambda: 1)
    adapter.load_config(CONFIG)
    return adapter


def _volts(code):
    return code / 2**23 * 2.5


def test_it_is_the_quadrature_sign_correction_port():
    assert isinstance(_adapter(), IQuadratureSignCorrectionPort)


def test_nothing_is_corrected_until_a_factor_is_given():
    adapter = _adapter()

    sample = adapter.measurement_from_raw(RAW, datetime.now())

    assert adapter.get_quadrature_correction_factor() == 1
    assert sample.voltage_x_quadrature == pytest.approx(_volts(2000))
    assert sample.voltage_z_quadrature == pytest.approx(_volts(6000))


def test_factor_minus_one_inverts_the_three_quadrature_voltages_only():
    adapter = _adapter()
    adapter.set_quadrature_correction_factor(-1)

    sample = adapter.measurement_from_raw(RAW, datetime.now())

    assert (sample.voltage_x_in_phase, sample.voltage_y_in_phase, sample.voltage_z_in_phase) == pytest.approx(
        (_volts(1000), _volts(3000), _volts(5000))
    )
    assert (sample.voltage_x_quadrature, sample.voltage_y_quadrature, sample.voltage_z_quadrature) == pytest.approx(
        (-_volts(2000), -_volts(4000), -_volts(6000))
    )


def test_back_to_plus_one_reads_as_is_again():
    adapter = _adapter()
    adapter.set_quadrature_correction_factor(-1)
    adapter.set_quadrature_correction_factor(1)

    sample = adapter.measurement_from_raw(RAW, datetime.now())

    assert sample.voltage_y_quadrature == pytest.approx(_volts(4000))


@pytest.mark.parametrize("factor", [0, 2, -2])
def test_any_other_factor_is_refused(factor):
    adapter = _adapter()

    with pytest.raises(ValueError):
        adapter.set_quadrature_correction_factor(factor)
    assert adapter.get_quadrature_correction_factor() == 1
