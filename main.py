import argparse
import multiprocessing as mp
from time import sleep

from dmx import DEFAULT_FIXTURE, FIXTURE_PROFILES, Fixture, MovingHeadState
from inputs import create_source
from shared_state import SharedState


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


def dmx_process(state: SharedState, fixture: Fixture) -> None:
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
        snap = state.read()
        if snap.tilt != 0 and snap.pan != 0:
            break
        sleep(0.1)

    while True:
        snap = state.read()
        pan = move_axis(pan, axis_distance(snap.pan))
        tilt = move_axis(tilt, -axis_distance(snap.tilt))
        zoom = max(0, min(255, zoom + int(axis_distance(snap.zoom) * 0.2)))

        if state.consume("light_toggle"):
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
    source = create_source("evdev")
    p_input = mp.Process(target=source.run, args=(shared_state,))
    p_dmx = mp.Process(target=dmx_process, args=(shared_state, fixture))

    p_input.start()
    p_dmx.start()
    p_input.join()
    p_dmx.join()

    print(shared_state.read())


if __name__ == "__main__":
    main()
