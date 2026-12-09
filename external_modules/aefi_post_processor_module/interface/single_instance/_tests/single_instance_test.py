"""The channel of the open window, through a real local socket: the app asks from a worker thread, as it does at the
end of a scan, while the window's event loop answers."""

from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest

from ..single_instance import SingleInstanceChannel, ask_running_window


@pytest.fixture
def channel_name():
    return f"aefi-post-processor-test-{uuid4().hex}"


def _ask_from_a_worker_thread(qtbot, folder, channel_name):
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(ask_running_window, folder, channel_name)
        qtbot.waitUntil(future.done, timeout=10_000)
        return future.result()


def test_the_open_window_is_told_the_folder_and_its_yes_reaches_the_app(qtbot, channel_name):
    asked = []
    channel = SingleInstanceChannel(lambda folder: asked.append(folder) or True, channel_name)

    shown = _ask_from_a_worker_thread(qtbot, r"C:\exports\2026-12-09_stepScan_ligne", channel_name)

    assert shown is True
    assert asked == [r"C:\exports\2026-12-09_stepScan_ligne"]
    assert channel.listening


def test_a_window_that_does_not_cover_the_folder_says_no(qtbot, channel_name):
    channel = SingleInstanceChannel(lambda folder: False, channel_name)

    assert _ask_from_a_worker_thread(qtbot, "/elsewhere/scan", channel_name) is False
    assert channel.listening


def test_a_window_that_fails_to_show_says_no_instead_of_leaving_the_app_waiting(qtbot, channel_name):
    def broken(folder):
        raise RuntimeError("panel gone")

    channel = SingleInstanceChannel(broken, channel_name)

    assert _ask_from_a_worker_thread(qtbot, "/exports/scan", channel_name) is False
    assert channel.listening


def test_without_an_open_window_the_app_hears_no_at_once(qtbot, channel_name):
    assert _ask_from_a_worker_thread(qtbot, "/exports/scan", channel_name) is False
