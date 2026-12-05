"""The MCU link process, on the simulated MCU: commands, stream, stream restarts,
and the continuous acquisition adapter reading the stream."""

import functools
import time
from datetime import datetime

import pytest

from application.shared.aefi_acquisition_service.dtos.aefi_acquisition_dtos import AefiAcquisitionConfig
from infrastructure.hardware.ads131a04.adapter_aefi_acquisition_ads131a04.adapter_aefi_acquisition_ads131a04 import (
    AdapterAefiAcquisitionAds131a04,
)
from infrastructure.hardware.ads131a04.adapter_i_acquistion_port_ads131a04.adapter_i_acquistion_port_ads131a04 import (
    ADS131A04Adapter,
)
from infrastructure.hardware.micro_controller.fake.fake_micro_controller import FakeMCUSerialCommunicator
from infrastructure.hardware.micro_controller.mcu_link_process.mcu_link_process import McuLinkProcessCommunicator
from infrastructure.in_memory_event_bus.in_memory_event_bus import InMemoryEventBus

ADC_CONFIG = {"oversampling_ratio": 4096, "reference_voltage": 2.442,
              "channels": {str(c): {"gain": 1} for c in range(1, 9)}}


@pytest.fixture
def link():
    link = McuLinkProcessCommunicator(
        # Picklable: built inside the child process.
        communicator_factory=functools.partial(FakeMCUSerialCommunicator, acquisition_delay_s=0.002),
        n_avg_reader=functools.partial(int, 1),
    )
    yield link
    link.close()


def test_send_command_before_connect_is_refused():
    assert McuLinkProcessCommunicator().send_command("a14") == (False, "Not connected")


def test_commands_are_answered_by_the_link_process(link):
    assert link.connect("COM_TEST", 1500000)
    assert link.ser.is_open
    assert (link.port, link.baudrate) == ("COM_TEST", 1500000)
    assert link.send_command("a14") == (True, "OK")


def test_stream_delivers_timestamped_samples_in_order(link):
    link.connect("COM_TEST")
    link.start_stream()
    samples = [link.next_raw_sample(2.0) for _ in range(20)]
    link.stop_stream()
    assert all(sample is not None for sample in samples)
    times = [timestamp for _, timestamp in samples]
    assert times == sorted(times)
    assert all(len(response.split("\t")) >= 6 for response, _ in samples)


def test_a_command_is_served_between_two_samples_while_streaming(link):
    link.connect("COM_TEST")
    link.start_stream()
    link.next_raw_sample(2.0)
    started = time.perf_counter()
    answer = link.send_command("a14")
    elapsed = time.perf_counter() - started
    link.stop_stream()
    assert answer == (True, "OK")
    assert elapsed < 0.5


def test_samples_of_a_stopped_stream_are_not_delivered_to_the_next(link):
    link.connect("COM_TEST")
    link.start_stream()
    time.sleep(0.1)  # samples pile up unread
    link.stop_stream()
    restarted_at = datetime.now()
    link.start_stream()
    first = link.next_raw_sample(2.0)
    link.stop_stream()
    assert first is not None
    assert first[1] >= restarted_at


def test_continuous_acquisition_publishes_the_streamed_samples(link):
    link.connect("COM_TEST")
    adapter = ADS131A04Adapter(link)
    adapter.load_config(ADC_CONFIG)
    bus = InMemoryEventBus()
    received = []
    bus.subscribe("aefivoltagesampleacquired", received.append)
    executor = AdapterAefiAcquisitionAds131a04(bus, link=link)
    executor.start(AefiAcquisitionConfig(), adapter)
    deadline = time.monotonic() + 10.0
    while len(received) < 10 and time.monotonic() < deadline:
        time.sleep(0.01)
    executor.stop()
    assert [event.sample_index for event in received[:10]] == list(range(10))
    assert not executor.is_running()
