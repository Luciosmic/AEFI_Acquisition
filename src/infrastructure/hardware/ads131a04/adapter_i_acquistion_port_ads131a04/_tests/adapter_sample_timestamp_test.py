"""Each sample is dated precisely enough to time the stream.

2026-12-04 on the bench: the acquisition throughput characterization stopped on
"at least one positive sample period is required". Under Python 3.11 on Windows,
datetime.now() advances by 1 to 15.6 ms depending on the system timer, while
the MCU returns a sample every few milliseconds: consecutive samples got the
same time, so a period of zero.
"""

from datetime import datetime, timedelta
from typing import Any, Tuple

from infrastructure.hardware.ads131a04.adapter_i_acquistion_port_ads131a04.adapter_i_acquistion_port_ads131a04 import (
    ADS131A04Adapter,
)


class InstantCommunicator:
    """Replies at once: faster than any MCU round-trip."""

    def send_command(self, command: str) -> Tuple[bool, str]:
        return True, "\t".join(["0"] * 6)


ADC_CONFIG = {
    "channels": {str(ch): {"gain": 1, "enabled": True} for ch in range(1, 9)},
    "oversampling_ratio": 4096,
    "reference_voltage": 2.442,
}


def _adapter(**kwargs: Any) -> ADS131A04Adapter:
    adapter = ADS131A04Adapter(InstantCommunicator(), n_avg_reader=lambda: 1, **kwargs)
    adapter.load_config(ADC_CONFIG)
    return adapter


def test_back_to_back_samples_get_strictly_increasing_times() -> None:
    adapter = _adapter()

    times = [adapter.request_raw_sample()[1] for _ in range(50)]

    gaps = [later - earlier for earlier, later in zip(times, times[1:])]
    assert all(gap > timedelta(0) for gap in gaps)


def test_sample_time_stays_on_the_wall_clock() -> None:
    adapter = _adapter()

    before = datetime.now()
    _, timestamp = adapter.request_raw_sample()
    after = datetime.now()

    # The wall clock itself may lag by one tick (15.6 ms) on Windows.
    tick = timedelta(milliseconds=20)
    assert before - tick <= timestamp <= after + tick


def test_the_clock_is_injectable() -> None:
    frozen = datetime(2026, 12, 4, 12, 0, 0)
    adapter = _adapter(clock=lambda: frozen)

    assert adapter.request_raw_sample()[1] == frozen
    assert adapter.acquire_sample().timestamp == frozen
