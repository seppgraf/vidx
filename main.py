import argparse
import multiprocessing as mp
from multiprocessing.synchronize import Event
from time import sleep

from dmx import DEFAULT_FIXTURE, FIXTURE_PROFILES, Fixture, MovingHeadState
from inputs import create_source
from shared_state import SharedState

# Seconds the DMX loop waits for the shared state before it skips the movement of one cycle.
STATE_TIMEOUT = 0.05


def axis_distance(value: int) -> int:
    if value > 137:
        return value - 137
    if value < 117:
        return value - 117
    return 0


def move_axis(position: float, distance: int) -> float:
    if distance == 0:
        return position
    step = distance * distance * 0.05 + 0.1
    if distance > 0:
        return min(position + step, 0xFFFF)
    return max(position - step, 0)


def dmx_process(state: SharedState, fixture: Fixture, controller_lost: Event) -> None:
    from pyudmx import pyudmx

    print("DMX process started")
    initial = MovingHeadState()
    pan = float(initial.pan)
    tilt = float(initial.tilt)
    zoom = initial.zoom
    light_on = initial.light_on

    print("Opening DMX controller...")
    dmxdev = pyudmx.uDMXDevice()
    dmxdev.open()
    print(dmxdev.Device)
    dmxdev.send_multi_value(1, fixture.startup_frame())

    while True:
        try:
            snap = state.read(STATE_TIMEOUT)
            if snap.tilt != 0 and snap.pan != 0:
                break
        except TimeoutError:
            pass
        sleep(0.1)

    while True:
        if controller_lost.is_set():
            light_on = False  # and pan, tilt and zoom keep their values
        else:
            try:
                snap = state.read(STATE_TIMEOUT)
                light_pressed = state.consume("light_toggle", STATE_TIMEOUT)
            except TimeoutError:
                pass  # hold for this cycle
            else:
                pan = move_axis(pan, axis_distance(snap.pan))
                tilt = move_axis(tilt, -axis_distance(snap.tilt))
                zoom = max(0, min(255, zoom + int(axis_distance(snap.zoom) * 0.2)))
                if light_pressed:
                    light_on = not light_on

        frame = fixture.serialize(MovingHeadState(
            pan=int(pan), tilt=int(tilt), zoom=zoom, light_on=light_on,
        ))
        dmxdev.send_multi_value(1, frame)
        sleep(0.1)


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
    source = create_source("evdev")
    p_input = mp.Process(target=source.run, args=(shared_state,))
    p_dmx = mp.Process(target=dmx_process, args=(shared_state, fixture, controller_lost))

    p_input.start()
    p_dmx.start()
    p_input.join()  # returns however the input process ended, even if it was killed
    controller_lost.set()
    print("Controller lost: the lamp holds its position with the light off. Restart VIDX to continue.",
          flush=True)
    p_dmx.join()

    print(shared_state.read())


if __name__ == "__main__":
    main()
