from domain.frequency_sweep.errors.instrument_reference_not_applicable_error import InstrumentReferenceNotApplicableError


def test_porte_le_balayage_et_la_raison() -> None:
    error = InstrumentReferenceNotApplicableError("abc", "mode différent")
    assert isinstance(error, ValueError)
    assert error.sweep_id == "abc"
    assert error.reason == "mode différent"
    assert "mode différent" in str(error)
