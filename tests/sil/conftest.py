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

    def __init__(self, log_path, args, events, controller_lost, adapter):
        self.log_path = log_path
        scenario = {"events": events, "controller_lost": controller_lost, "adapter": adapter}
        self.process = subprocess.Popen(
            [sys.executable, "main.py", *args],
            cwd=ROOT,
            env=os.environ | {"PYTHONPATH": str(STUBS), "VIDX_SIL": json.dumps(scenario),
                              "VIDX_SIL_LOG": str(log_path)},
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

    def start(*args, events=(), controller_lost=False, adapter=True):
        vidx = Vidx(tmp_path / f"{len(running)}.log", args, list(events), controller_lost, adapter)
        running.append(vidx)
        return vidx

    yield start
    for vidx in running:
        vidx.kill()
        vidx.process.stdout.close()
