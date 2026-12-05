"""
AD9106 controller: re-export of the published driver package.

The code lives in ad9106_ads131a04.ad9106_controller (AD9106_ADS131A04 repo, installed as a uv dependency
pinned to a tag). This module keeps its AEFI path so that existing imports keep
working. See ad9106_controller_intention.md.
"""

from ad9106_ads131a04.ad9106_controller import (  # noqa: F401 — re-exported
    AD9106Controller as AD9106Controller,
    AD9106_CODE_STEP as AD9106_CODE_STEP,
    ad9106_effective_code as ad9106_effective_code,
)
