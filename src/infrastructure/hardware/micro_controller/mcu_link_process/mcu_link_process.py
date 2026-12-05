"""
MCU Link Process

See mcu_link_process_intention.md.
"""

from __future__ import annotations

import itertools
import logging
import multiprocessing
import queue
import threading
from typing import Callable, Optional, Tuple

logger = logging.getLogger(__name__)

_COMMAND_TIMEOUT_S = 5.0
_PROCESS_START_TIMEOUT_S = 30.0


def run_mcu_link(communicator_factory, n_avg_reader, requests, replies, samples) -> None:
    """Child process: sole owner of the MCU serial link.

    Serves the requests of the application process one by one and, while a
    stream is on, acquires back-to-back between them. A sample goes to
    `samples` without waiting for anyone: the queue is unbounded and its
    reader lives in another process."""
    # Imported here: the child builds its own adapter, the parent never needs it.
    from infrastructure.hardware.ads131a04.adapter_i_acquistion_port_ads131a04.adapter_i_acquistion_port_ads131a04 import (
        ADS131A04Adapter,
    )

    communicator = communicator_factory()
    adapter = ADS131A04Adapter(communicator, n_avg_reader=n_avg_reader)
    generation: Optional[int] = None  # stream on: the number its samples carry
    replies.put(("ready", None))
    while True:
        try:
            request = requests.get_nowait() if generation is not None else requests.get()
        except queue.Empty:
            request = None
        if request is not None:
            kind, request_id, *args = request
            if kind == "exit":
                communicator.disconnect()
                replies.put((request_id, None))
                return
            try:
                if kind == "connect":
                    result = communicator.connect(*args)
                elif kind == "disconnect":
                    generation = None
                    result = communicator.disconnect()
                elif kind == "command":
                    result = communicator.send_command(*args)
                elif kind == "stream":
                    generation = args[0]
                    result = None
                else:
                    result = RuntimeError(f"unknown request {kind!r}")
            except Exception as error:  # the link must survive a failed request
                result = error
            replies.put((request_id, result))
            continue  # pending requests first: a command never waits more than one sample
        try:
            response, timestamp = adapter.request_raw_sample()
            samples.put((generation, response, timestamp))
        except Exception as error:
            samples.put((generation, error, None))
            generation = None  # the application decides whether to restart


class McuLinkProcessCommunicator:
    """Application-side stand-in for MCU_SerialCommunicator: same contract
    (connect, disconnect, send_command, port, baudrate, ser.is_open), every
    call forwarded to the link process. Adds the stream of raw samples."""

    def __init__(
        self,
        communicator_factory: Optional[Callable] = None,
        n_avg_reader: Optional[Callable[[], int]] = None,
        command_timeout_s: float = _COMMAND_TIMEOUT_S,
    ) -> None:
        """`communicator_factory`: builds the real transport inside the child
        (default MCU_SerialCommunicator; tests pass a picklable fake).
        `n_avg_reader`: picklable n_avg source for the child (default: its
        adapter reads mcu_last_config.json, relative to the shared cwd)."""
        if communicator_factory is None:
            from infrastructure.hardware.micro_controller.mcu_serial_communicator import MCU_SerialCommunicator

            communicator_factory = MCU_SerialCommunicator
        self._factory = communicator_factory
        self._n_avg_reader = n_avg_reader
        self._timeout_s = command_timeout_s
        self._context = multiprocessing.get_context("spawn")
        self._process = None
        self._requests = self._replies = self._samples = None
        self._call_lock = threading.Lock()
        self._ids = itertools.count(1)
        self._generations = itertools.count(1)
        self._generation: Optional[int] = None
        self.port: Optional[str] = None
        self.baudrate: Optional[int] = None
        self.ser = _LinkHandle()

    # -- MCU_SerialCommunicator contract ------------------------------------------

    def connect(self, port, baudrate=9600) -> bool:
        self._ensure_started()
        connected = self._call("connect", port, baudrate)
        if connected:
            self.port, self.baudrate = port, baudrate
        self.ser.is_open = bool(connected)
        return bool(connected)

    def disconnect(self) -> None:
        self._generation = None
        if self._is_alive():
            self._call("disconnect")
        self.ser.is_open = False

    def send_command(self, command) -> Tuple[bool, str]:
        if not self._is_alive():
            return False, "Not connected"
        try:
            return tuple(self._call("command", command))
        except Exception as error:
            logger.exception("MCU link: command %r failed", command)
            return False, str(error)

    # -- stream of raw samples ------------------------------------------------------

    def start_stream(self) -> None:
        """The child acquires back-to-back from now on. Samples of an earlier
        stream still in flight are dropped by next_raw_sample."""
        self._generation = next(self._generations)
        self._call("stream", self._generation)

    def stop_stream(self) -> None:
        self._generation = None
        if self._is_alive():
            self._call("stream", None)

    def next_raw_sample(self, timeout_s: float):
        """(response, timestamp) of the next sample of the current stream, or
        None if none came within timeout_s. Raises the child's acquisition error."""
        while True:
            try:
                generation, response, timestamp = self._samples.get(timeout=timeout_s)
            except queue.Empty:
                return None
            if generation != self._generation:
                continue
            if isinstance(response, Exception):
                raise RuntimeError(f"MCU link acquisition failed: {response}") from response
            return response, timestamp

    def close(self) -> None:
        """Stops the link process (the port closes with it)."""
        if not self._is_alive():
            return
        try:
            self._call("exit")
        except Exception:
            logger.exception("MCU link: exit request failed")
        self._process.join(timeout=2.0)
        if self._process.is_alive():
            self._process.terminate()
        self.ser.is_open = False

    # -- internals ------------------------------------------------------------------

    def _is_alive(self) -> bool:
        return self._process is not None and self._process.is_alive()

    def _ensure_started(self) -> None:
        if self._is_alive():
            return
        self._requests = self._context.Queue()
        self._replies = self._context.Queue()
        self._samples = self._context.Queue()
        self._process = self._context.Process(
            target=run_mcu_link,
            args=(self._factory, self._n_avg_reader, self._requests, self._replies, self._samples),
            name="mcu-link",
            daemon=True,  # never outlives the application
        )
        self._process.start()
        tag, _ = self._replies.get(timeout=_PROCESS_START_TIMEOUT_S)
        if tag != "ready":
            raise RuntimeError(f"MCU link process did not start: {tag!r}")
        logger.info("MCU link process started (pid %s)", self._process.pid)

    def _call(self, kind, *args):
        with self._call_lock:
            request_id = next(self._ids)
            self._requests.put((kind, request_id, *args))
            while True:
                reply_id, result = self._replies.get(timeout=self._timeout_s)
                if reply_id == request_id:
                    break  # an older id is the late reply of a timed-out call
        if isinstance(result, Exception):
            raise result
        return result


class _LinkHandle:
    """What MCULifecycleAdapter.verify_all() reads (`communicator.ser.is_open`)."""

    def __init__(self) -> None:
        self.is_open = False
