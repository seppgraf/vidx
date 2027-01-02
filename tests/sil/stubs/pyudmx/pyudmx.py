"""Simulated uDMX adapter with the interface and error behaviour of udmx-pyusb 2.0."""

import json
import os
import time

from sil_log import log


class uDMXDevice:
    Device = None
    sent = 0  # the counters belong to the adapter, so they survive a new uDMXDevice
    outage_end = None
    timed_out = False
    first_open = None

    def open(self):
        scenario = json.loads(os.environ["VIDX_SIL"])
        log("adapter_opening", pid=os.getpid())
        time.sleep(scenario["adapter_delay"])
        cls = uDMXDevice
        cls.first_open = cls.first_open or time.monotonic()
        if scenario["late"] and time.monotonic() < cls.first_open + scenario["late"][0]:
            log("adapter_open", found=False)
            if scenario["late"][1] == "error":
                raise OSError(13, "Access denied (insufficient permissions)")
            return False
        unplugged = cls.outage_end is not None and time.monotonic() < cls.outage_end
        self.Device = "simulated adapter" if scenario["adapter"] and not unplugged else None
        self.stale = False
        log("adapter_open", found=self.Device is not None)
        return self.Device is not None

    def send_multi_value(self, channel, values):
        if self.Device is None:
            raise ValueError("No usb device opened")
        cls, scenario = uDMXDevice, json.loads(os.environ["VIDX_SIL"])
        if scenario["hang_at"] == cls.sent + 1:
            log("hang")
            time.sleep(3600)
        if scenario["timeout_at"] == cls.sent + 1 and not cls.timed_out:
            cls.timed_out = True
            log("outage")
            time.sleep(1)  # the default timeout of pyusb
            raise OSError(110, "Operation timed out")
        reached = [cls.sent + 1, "light on"] if values[7] else [cls.sent + 1]
        due = scenario["outage"] and scenario["outage"][0] in reached
        if due and cls.outage_end is None:
            cls.outage_end = time.monotonic() + scenario["outage"][1]
            self.stale = True
            log("outage")
        if self.stale:  # like an unplugged USB device: only opening it again helps
            raise OSError(19, "No such device (it may have been disconnected)")
        cls.sent += 1
        log("frame", channel=channel, values=list(values))
        return len(values)

    def close(self):
        log("adapter_close")
        self.Device = None
