"""The channel of the open window, through a real local socket. The app asks from its own process, as it does at the
end of a scan, while this process runs the window's event loop: in a single process the blocking ask would hold the
interpreter lock and the window could never answer."""

import subprocess
import sys
from pathlib import Path
from uuid import uuid4

import pytest

from ..single_instance import SingleInstanceChannel

_EXTERNAL_MODULES = Path(__file__).resolve().parents[4]
_ASK = (
    "import sys\n"
    "from aefi_post_processor_module.interface.single_instance.single_instance import ask_running_window\n"
    "print(ask_running_window(sys.argv[1], sys.argv[2]))\n"
)


@pytest.fixture
def channel_name():
    return f"aefi-post-processor-test-{uuid4().hex}"


def _ask_from_the_app_process(qtbot, folder, channel_name) -> bool:
    app = subprocess.Popen(
        [sys.executable, "-c", _ASK, folder, channel_name],
        cwd=_EXTERNAL_MODULES, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )
    qtbot.waitUntil(lambda: app.poll() is not None, timeout=20_000)
    out, err = app.communicate()
    assert app.returncode == 0, err
    return out.strip().splitlines()[-1] == "True"


def test_the_open_window_is_told_the_folder_and_its_yes_reaches_the_app(qtbot, channel_name):
    asked = []
    channel = SingleInstanceChannel(lambda folder: asked.append(folder) or True, channel_name)

    shown = _ask_from_the_app_process(qtbot, r"C:\exports\2026-12-09_stepScan_ligne", channel_name)

    assert shown is True
    assert asked == [r"C:\exports\2026-12-09_stepScan_ligne"]
    assert channel.listening


def test_a_window_that_does_not_cover_the_folder_says_no(qtbot, channel_name):
    channel = SingleInstanceChannel(lambda folder: False, channel_name)

    assert _ask_from_the_app_process(qtbot, "/elsewhere/scan", channel_name) is False
    assert channel.listening


def test_a_window_that_fails_to_show_says_no_instead_of_leaving_the_app_waiting(qtbot, channel_name):
    def broken(folder):
        raise RuntimeError("panel gone")

    channel = SingleInstanceChannel(broken, channel_name)

    assert _ask_from_the_app_process(qtbot, "/exports/scan", channel_name) is False
    assert channel.listening


def test_without_an_open_window_the_app_hears_no_at_once(qtbot, channel_name):
    assert _ask_from_the_app_process(qtbot, "/exports/scan", channel_name) is False
