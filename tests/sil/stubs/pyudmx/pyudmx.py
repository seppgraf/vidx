"""Simulated uDMX adapter with the interface and error behaviour of udmx-pyusb 2.0."""

import json
import os

from sil_log import log


class uDMXDevice:
    Device = None

    def open(self):
        if json.loads(os.environ["VIDX_SIL"])["adapter"]:
            self.Device = "simulated adapter"
        log("adapter_open", found=self.Device is not None)
        return self.Device is not None

    def send_multi_value(self, channel, values):
        if self.Device is None:
            raise ValueError("No usb device opened")
        log("frame", channel=channel, values=list(values))
        return len(values)

    def close(self):
        log("adapter_close")
        self.Device = None
