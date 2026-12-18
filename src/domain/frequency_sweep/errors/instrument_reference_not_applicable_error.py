"""Refused promise: a reference only applies where it was measured (see instrument_reference_not_applicable_error_intention.md)."""


class InstrumentReferenceNotApplicableError(ValueError):
    def __init__(self, sweep_id: str, reason: str):
        super().__init__(f"Instrument reference {sweep_id} not applicable: {reason}")
        self.sweep_id = sweep_id
        self.reason = reason
