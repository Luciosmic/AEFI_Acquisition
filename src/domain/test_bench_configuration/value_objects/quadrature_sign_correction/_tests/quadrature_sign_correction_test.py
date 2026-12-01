"""QuadratureSignCorrection: the factor applied to the quadrature voltages read by the ADC."""
import dataclasses

import pytest

from domain.test_bench_configuration.value_objects.quadrature_sign_correction.quadrature_sign_correction import (
    QuadratureSignCorrection,
)


def test_a_board_declaring_minus_one_has_its_quadrature_multiplied_by_minus_one():
    correction = QuadratureSignCorrection.from_declared(-1.0)

    assert correction.is_declared
    assert correction.declared_sign == -1
    assert correction.factor == -1


def test_a_board_declaring_plus_one_is_left_as_is():
    correction = QuadratureSignCorrection.from_declared(1.0)

    assert correction.is_declared
    assert correction.factor == 1


def test_an_undeclared_sign_corrects_nothing_and_says_so():
    correction = QuadratureSignCorrection.from_declared(None)

    assert not correction.is_declared
    assert correction.declared_sign is None
    assert correction.factor == 1


@pytest.mark.parametrize("value", [0.0, 0.5, -0.5, 2.0, -2.0])
def test_any_other_sign_is_refused(value):
    with pytest.raises(ValueError):
        QuadratureSignCorrection.from_declared(value)


def test_the_constructor_refuses_any_other_sign_too():
    with pytest.raises(ValueError):
        QuadratureSignCorrection(0)


def test_it_is_immutable():
    correction = QuadratureSignCorrection(-1)

    with pytest.raises(dataclasses.FrozenInstanceError):
        correction.declared_sign = 1  # type: ignore[misc]
