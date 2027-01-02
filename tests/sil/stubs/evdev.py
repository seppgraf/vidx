"""Simulated controller. Plays the events from the scenario in VIDX_SIL."""

import json
import os
import time
from types import SimpleNamespace

from sil_log import log


class InputDevice:
    name = "simulated controller"
    info = "simulated"

    def __init__(self, path):
        self.scenario = json.loads(os.environ["VIDX_SIL"])
        log("controller_open", path=path, pid=os.getpid())

    def absinfo(self, axis):
        return SimpleNamespace(value=self.scenario["initial"].get(str(axis), 0))

    def read_loop(self):
        for delay, event_type, code, value in self.scenario["events"]:
            time.sleep(delay)
            yield SimpleNamespace(type=event_type, code=code, value=value)
        if self.scenario["controller_lost"]:
            log("controller_lost")
            if self.scenario["controller_lost"] == "read loop returns":
                return
            if self.scenario["controller_lost"] == "other error":
                raise RuntimeError("simulated defect in the input process")
            raise OSError(19, "No such device")
        while True:
            time.sleep(1)
