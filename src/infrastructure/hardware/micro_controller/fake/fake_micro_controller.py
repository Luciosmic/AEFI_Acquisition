"""
Fake MCU serial communicator: re-export of the published driver package.

The code lives in ad9106_ads131a04.fake.fake_mcu_serial_communicator (AD9106_ADS131A04 repo, installed as a uv dependency
pinned to a tag). This module keeps its AEFI path so that existing imports keep
working. See fake_micro_controller_intention.md.
"""

from ad9106_ads131a04.fake.fake_mcu_serial_communicator import (  # noqa: F401 — re-exported
    FakeMCUSerialCommunicator as FakeMCUSerialCommunicator,
)
