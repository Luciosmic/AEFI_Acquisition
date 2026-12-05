"""
ADS131A04 controller: re-export of the published driver package.

The code lives in ad9106_ads131a04.ads131_controller (AD9106_ADS131A04 repo, installed as a uv dependency
pinned to a tag). This module keeps its AEFI path so that existing imports keep
working. See ads131_controller_intention.md.
"""

from ad9106_ads131a04.ads131_controller import (  # noqa: F401 — re-exported
    ADS131Controller as ADS131Controller,
)
