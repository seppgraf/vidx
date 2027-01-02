import argparse
import multiprocessing as mp
import os
from multiprocessing.connection import wait
from multiprocessing.sharedctypes import Synchronized
from multiprocessing.synchronize import Event
from time import monotonic, sleep
from typing import NoReturn

from dmx import DEFAULT_FIXTURE, FIXTURE_PROFILES, Fixture, MovingHeadState
from dmx_output import OUTPUT_TIMEOUT, DmxOutput
from inputs import create_source
from shared_state import DEAD_ZONE, SharedState

# Seconds the DMX loop waits for the shared state before it skips the movement of one cycle.
STATE_TIMEOUT = 0.05
# Seconds the DMX process has to start before it opens the adapter. Generous, because a Pi is slow.
START_TIMEOUT = 30.0


def axis_distance(value: int) -> int:
    if value > DEAD_ZONE[-1]:
        return value - DEAD_ZONE[-1]
    if value < DEAD_ZONE[0]:
        return value - DEAD_ZONE[0]
    return 0


def move_axis(position: float, distance: int) -> float:
    if distance == 0:
        return position
    step = distance * distance * 0.05 + 0.1
    if distance > 0:
        return min(position + step, 0xFFFF)
    return max(position - step, 0)


class CentringHold:
    """Holds pan and tilt, and zoom, until their axes were centred (specs/003-restart-and-recovery.md)."""

    def __init__(self, state: SharedState) -> None:
        self._state = state
        self._restart = False
        self.stick_free = False
        self.zoom_free = False

    def restart(self) -> None:
        """Hold again. From now on, only a stick that is or gets centred ends the hold."""
        self._restart = True
        self.stick_free = self.zoom_free = False
        try:
            self.update()
        except TimeoutError:
            pass  # the next update tries again

    def update(self) -> None:
        """Check whether the axes were centred. Raises TimeoutError like SharedState.read."""
        if self._restart:
            self._state.consume("stick_centred", STATE_TIMEOUT)
            self._state.consume("zoom_centred", STATE_TIMEOUT)
            snap = self._state.read(STATE_TIMEOUT)
            self.stick_free = snap.pan in DEAD_ZONE and snap.tilt in DEAD_ZONE
            self.zoom_free = snap.zoom in DEAD_ZONE
            self._restart = False
        self.stick_free = self.stick_free or self._state.consume("stick_centred", STATE_TIMEOUT)
        self.zoom_free = self.zoom_free or self._state.consume("zoom_centred", STATE_TIMEOUT)


def dmx_process(state: SharedState, fixture: Fixture, controller_lost: Event,
                output_deadline: "Synchronized[float]") -> None:
    print("DMX process started", flush=True)
    initial = MovingHeadState()
    pan = float(initial.pan)
    tilt = float(initial.tilt)
    zoom = initial.zoom
    light_on = initial.light_on

    def live_frame() -> list[int]:
        return fixture.serialize(MovingHeadState(
            pan=int(pan), tilt=int(tilt), zoom=zoom, light_on=light_on and not controller_lost.is_set(),
        ))

    hold = CentringHold(state)
    output = DmxOutput(output_deadline)
    if output.send(fixture.startup_frame):
        hold.restart()

    while True:
        output.nothing_to_send()
        try:
            snap = state.read(STATE_TIMEOUT)
            if snap.tilt != 0 and snap.pan != 0:
                break
        except TimeoutError:
            pass
        sleep(0.1)

    reported: bool | None = None  # whether the stick was free in the last message about it
    while True:
        if controller_lost.is_set():
            light_on = False  # and pan, tilt and zoom keep their values
        else:
            try:
                hold.update()
                snap = state.read(STATE_TIMEOUT)
                light_pressed = state.consume("light_toggle", STATE_TIMEOUT)
            except TimeoutError:
                pass  # hold for this cycle
            else:
                if hold.stick_free:
                    pan = move_axis(pan, axis_distance(snap.pan))
                    tilt = move_axis(tilt, -axis_distance(snap.tilt))
                if hold.zoom_free:
                    zoom = max(0, min(255, zoom + int(axis_distance(snap.zoom) * 0.2)))
                if light_pressed:
                    light_on = not light_on
            if hold.stick_free != reported:
                reported = hold.stick_free
                print("Movement enabled" if reported else "Waiting for the stick to be centred", flush=True)

        if output.send(live_frame):
            hold.restart()
            reported = None
        sleep(0.1)


def end(reason: str, *processes: mp.Process) -> NoReturn:
    """End VIDX with an error, so that systemd can start it again."""
    print(f"Ending: {reason}", flush=True)
    for process in processes:
        process.kill()
    for process in processes:
        process.join(1)
    # Not sys.exit: it would wait without limit for a process that is stuck in the USB driver.
    os._exit(1)


def supervise(p_input: mp.Process, p_dmx: mp.Process, controller_lost: Event,
              output_deadline: "Synchronized[float]") -> NoReturn:
    """Report a lost controller, and end VIDX when the DMX output has failed."""
    while True:
        watched = [p_dmx.sentinel] if controller_lost.is_set() else [p_dmx.sentinel, p_input.sentinel]
        wait(watched, timeout=max(0.0, min(0.5, output_deadline.value - monotonic())))
        if not controller_lost.is_set() and not p_input.is_alive():  # however it ended, even if killed
            controller_lost.set()
            print("Controller lost. Restart VIDX to continue.", flush=True)
        if not p_dmx.is_alive():
            end(f"the DMX process ended with exit code {p_dmx.exitcode}", p_dmx, p_input)
        if monotonic() > output_deadline.value:
            end(f"no DMX output for {OUTPUT_TIMEOUT:.0f} s", p_dmx, p_input)


def main() -> None:
    parser = argparse.ArgumentParser(description="Control a DMX moving head with a game controller.")
    parser.add_argument("--fixture", choices=FIXTURE_PROFILES, default=DEFAULT_FIXTURE,
                        help=f"fixture profile (default: {DEFAULT_FIXTURE})")
    parser.add_argument("--dmx-address", type=int, default=1,
                        help="fixture start address (default: 1)")
    args = parser.parse_args()
    try:
        fixture = Fixture(FIXTURE_PROFILES[args.fixture], args.dmx_address)
    except ValueError as error:
        parser.error(str(error))

    shared_state = SharedState()
    controller_lost = mp.Event()
    # No lock: a killed process could keep it. A value read while it is written is off by far less than 1 s.
    output_deadline = mp.Value("d", monotonic() + START_TIMEOUT, lock=False)
    source = create_source("evdev")
    p_input = mp.Process(target=source.run, args=(shared_state,))
    p_dmx = mp.Process(target=dmx_process, args=(shared_state, fixture, controller_lost, output_deadline))

    p_input.start()
    p_dmx.start()
    supervise(p_input, p_dmx, controller_lost, output_deadline)


if __name__ == "__main__":
    main()
