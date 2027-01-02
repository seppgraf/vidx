"""Software in the loop: the unchanged main.py with both processes and simulated hardware."""

import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
STUBS = Path(__file__).parent / "stubs"


class Vidx:
    """One running program and what its simulated hardware has recorded."""

    def __init__(self, log_path, args, **scenario):
        self.log_path = log_path
        self.printed = ""
        self.process = subprocess.Popen(
            [sys.executable, "main.py", *args],
            cwd=ROOT,
            env=os.environ | {"PYTHONPATH": str(STUBS), "VIDX_SIL": json.dumps(scenario),
                              "VIDX_SIL_LOG": str(log_path),
                              "PYTHONUNBUFFERED": ""},  # empty means off, as under systemd
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
            start_new_session=True,  # so that kill() also reaches the two child processes
        )

    def records(self, kind):
        if not self.log_path.exists():
            return []
        lines = self.log_path.read_text().split("\n")[:-1]  # the last one may be incomplete
        return [r for r in map(json.loads, lines) if r["kind"] == kind]

    def frames(self):
        return [Frame(r) for r in self.records("frame")]

    def output(self):
        """What the program has printed so far."""
        os.set_blocking(self.process.stdout.fileno(), False)
        try:
            while chunk := os.read(self.process.stdout.fileno(), 65536):
                self.printed += chunk.decode()
        except BlockingIOError:
            pass
        return self.printed

    def exit_code(self, timeout):
        """Exit code of the main process, or None if it is still running after the timeout."""
        try:
            return self.process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            return None

    def wait_for(self, condition, what, timeout=10):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if condition():
                return
            time.sleep(0.02)
        self.kill()
        pytest.fail(f"no {what} within {timeout} s; program output:\n{self.process.stdout.read()}")

    def wait_for_frames(self, count):
        self.wait_for(lambda: len(self.records("frame")) >= count, f"{count} frames")
        return self.frames()

    def kill(self):
        try:
            os.killpg(self.process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        self.process.wait()


class Frame:
    """A transmission, decoded as a U'King ZQ02356 at the given start address."""

    def __init__(self, record):
        self.time, self.channel, self.values = record["time"], record["channel"], record["values"]

    def fixture(self, address=1):
        return self.values[address - 1:address + 12]

    @property
    def pan(self):
        return self.values[0] * 256 + self.values[1]

    @property
    def tilt(self):
        return self.values[2] * 256 + self.values[3]

    @property
    def zoom(self):
        return self.values[5]

    @property
    def light(self):
        return self.values[7], self.values[12]


@pytest.fixture
def start_vidx(tmp_path):
    running = []

    def start(*args, events=(), controller_lost=False, adapter=True, adapter_delay=0.0,
              initial=None, outage=None, hang_at=None, timeout_at=None,
              late=None):
        """initial: axis code -> value at start. outage: (first failing transmission, seconds).
        Instead of a number, "light on" means the first transmission that switches the light on.

        hang_at, timeout_at: number of the transmission that never returns or times out once.
        late: (seconds until the adapter can be opened, "error" or "not found" until then).
        """
        vidx = Vidx(tmp_path / f"{len(running)}.log", args, events=list(events),
                    controller_lost=controller_lost, adapter=adapter, adapter_delay=adapter_delay,
                    initial=initial or {}, outage=outage, hang_at=hang_at, timeout_at=timeout_at, late=late)
        running.append(vidx)
        return vidx

    yield start
    for vidx in running:
        vidx.kill()
        vidx.process.stdout.close()
