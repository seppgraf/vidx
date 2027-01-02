"""Sends frames to the DMX adapter and survives short failures of it (specs/003-restart-and-recovery.md)."""

from collections.abc import Callable
from multiprocessing.sharedctypes import Synchronized
from time import monotonic, sleep

RETRY_WAIT = 0.3  # seconds from a failed attempt to the next one, at most 0.5 (REQ-OUT-01)
LONG_INTERRUPTION = 2.0  # seconds after which the stick has to be centred again (REQ-OUT-02)
OUTPUT_TIMEOUT = 5.0  # seconds without output after which the main process ends VIDX (REQ-OUT-03)


class DmxOutput:
    """The adapter, and the time of the last successful transmission.

    `deadline` is shared with the main process, which ends VIDX when that time has passed. So a
    transmission that never returns is noticed too.
    """

    def __init__(self, deadline: "Synchronized[float]") -> None:
        from pyudmx import pyudmx  # imported lazily: hardware only

        self._device = pyudmx.uDMXDevice()
        self._is_open = False
        self._deadline = deadline
        self.nothing_to_send()

    def nothing_to_send(self) -> None:
        """Tell that the time until now was no interruption, because there was nothing to send."""
        self.last_success = monotonic()  # of a transmission, or the end of a wait on purpose
        self._deadline.value = self.last_success + OUTPUT_TIMEOUT

    def send(self, make_frame: Callable[[], list[int]]) -> bool:
        """Send a frame and return only when that succeeded. Returns whether a long interruption ended.

        make_frame is called for every attempt, so that a controller lost meanwhile has an effect.
        """
        failed = False
        while True:
            frame = make_frame()
            try:
                if not self._is_open:
                    self._open()
                self._device.send_multi_value(1, frame)
                break
            except (OSError, ValueError) as error:  # USBError is an OSError, NoBackendError a ValueError
                self._is_open = False
                if not failed:
                    print(f"DMX output interrupted: {error}", flush=True)
                failed = True
            sleep(RETRY_WAIT)
        before = self.last_success
        self.nothing_to_send()
        if failed:
            print("DMX output restored", flush=True)
        return self.last_success - before > LONG_INTERRUPTION

    def _open(self) -> None:
        if self._device.Device is not None:
            self._device.close()  # releases what is left of an adapter that failed
        if not self._device.open():
            raise OSError("no uDMX adapter found")
        self._is_open = True
        print(f"DMX adapter: {self._device.Device!r}", flush=True)
