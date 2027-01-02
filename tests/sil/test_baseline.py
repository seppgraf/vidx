"""Baseline behaviour of the whole program, from specs/001-baseline.md."""

from statistics import median

import pytest

CENTRE = 127
STARTUP = [127, 127, 127, 127, 127] + [0] * 507


def pan(value, after=0.0):
    return (after, 3, 0, value)


def tilt(value, after=0.0):
    return (after, 3, 1, value)


def zoom(value, after=0.0):
    return (after, 3, 4, value)


def light_button(value, after=0.0):
    return (after, 1, 310, value)


CENTRED = (zoom(CENTRE), pan(CENTRE), tilt(CENTRE))


def changes(values):
    """Differences between consecutive values, without the leading and trailing standstill."""
    steps = [b - a for a, b in zip(values, values[1:], strict=False)]
    while steps and steps[0] == 0:
        steps.pop(0)
    return steps


@pytest.mark.req("REQ-INP-04")
def test_controller_is_read_from_event4(start_vidx):
    vidx = start_vidx()
    vidx.wait_for(lambda: vidx.records("controller_open"), "controller access")
    assert [r["path"] for r in vidx.records("controller_open")] == ["/dev/input/event4"]


@pytest.mark.req("REQ-SYS-03", "REQ-SYS-04", "REQ-MOV-10", "REQ-ZOM-07", "REQ-LGT-01")
@pytest.mark.parametrize("first, second", [(pan(CENTRE), tilt(CENTRE, after=0.6)),
                                           (tilt(CENTRE), pan(CENTRE, after=0.6))])
def test_start_waits_for_pan_and_tilt(start_vidx, first, second):
    vidx = start_vidx(events=[first, second])
    frames = vidx.wait_for_frames(4)
    assert frames[0].values == STARTUP
    # Alone, the first axis does not start the loop: without the wait, 0.1 s would pass.
    assert frames[1].time - frames[0].time > 0.4
    assert [(f.pan, f.tilt, f.zoom, f.light) for f in frames[1:]] == [(0x7F00, 0x7F00, 0, (0, 0))] * 3


# A deflection of 20 moves 20² × 0.05 + 0.1 = 20.1 per cycle, seen as 20 or 21 in whole numbers.
@pytest.mark.req("REQ-MOV-08")
@pytest.mark.parametrize("event, axis, direction", [
    pytest.param(pan(157, after=0.3), "pan", 1, marks=pytest.mark.req("REQ-MOV-04")),
    pytest.param(pan(97, after=0.3), "pan", -1, marks=pytest.mark.req("REQ-MOV-05")),
    pytest.param(tilt(157, after=0.3), "tilt", -1, marks=pytest.mark.req("REQ-MOV-06")),
    pytest.param(tilt(97, after=0.3), "tilt", 1, marks=pytest.mark.req("REQ-MOV-07")),
])
def test_stick_moves_one_axis_in_the_specified_direction(start_vidx, event, axis, direction):
    vidx = start_vidx(events=[*CENTRED, event])
    frames = vidx.wait_for_frames(15)[1:]
    steps = changes([getattr(f, axis) for f in frames])
    assert len(steps) >= 5
    assert {step * direction for step in steps} <= {20, 21}
    assert sum(steps) * direction == pytest.approx(20.1 * len(steps), abs=1)
    other = "tilt" if axis == "pan" else "pan"
    assert {getattr(f, other) for f in frames} == {0x7F00}
    assert {f.zoom for f in frames} == {0}


@pytest.mark.req("REQ-ZOM-01", "REQ-ZOM-02", "REQ-ZOM-03", "REQ-ZOM-06")
def test_zoom_steps_and_limits(start_vidx):
    vidx = start_vidx(events=[*CENTRED, zoom(255, after=0.2), zoom(0, after=2.0)])
    vidx.wait_for(lambda: any(f.zoom == 255 for f in vidx.frames()) and vidx.frames()[-1].zoom == 0,
                  "zoom to 255 and back to 0")
    vidx.wait_for_frames(len(vidx.frames()) + 2)
    values = [f.zoom for f in vidx.frames()[1:]]
    top = values.index(255)
    rising = [v for v in values[:top + 1] if v]
    falling = values[len(values) - 1 - values[::-1].index(255):]
    assert rising == [*range(23, 254, 23), 255]
    assert falling[:13] == [255 - 23 * i for i in range(12)] + [0]
    assert set(falling[12:]) == {0}


@pytest.mark.req("REQ-ZOM-04")
def test_zoom_holds_its_value_in_the_dead_zone(start_vidx):
    vidx = start_vidx(events=[*CENTRED, zoom(157, after=0.2), zoom(137, after=0.5), zoom(117, after=0.5)])
    frames = vidx.wait_for_frames(18)
    held = frames[-1].zoom
    assert held > 0
    # Both limits of the dead zone together last at least 8 frames; rising values come before them.
    assert {f.zoom for f in frames[-8:]} == {held}


@pytest.mark.req("REQ-ZOM-05")
def test_zoom_step_is_truncated_toward_zero(start_vidx):
    # 106 is a deflection of -11 and gives -2.2; 148 is 11 and gives 2.2.
    vidx = start_vidx(events=[*CENTRED, zoom(148, after=0.2), zoom(106, after=1.0)])
    vidx.wait_for(lambda: len(vidx.frames()) > 15, "zoom movement")
    values = [f.zoom for f in vidx.frames()[1:]]
    steps = {b - a for a, b in zip(values, values[1:], strict=False)} - {0}
    assert steps == {2, -2}


@pytest.mark.req("REQ-LGT-01", "REQ-LGT-02", "REQ-DMX-05")
def test_each_press_toggles_the_light_once(start_vidx):
    press = [light_button(1, after=0.3), light_button(0, after=0.05)]
    vidx = start_vidx(events=[*CENTRED, *press, *press, *press])
    frames = vidx.wait_for_frames(16)
    states = [f.light for f in frames]
    switched = [states[0]] + [b for a, b in zip(states, states[1:], strict=False) if a != b]
    assert switched == [(0, 0), (255, 255), (0, 0), (255, 255)]


@pytest.mark.req("REQ-LGT-02")
def test_held_button_switches_the_light_once(start_vidx):
    # Held for about five cycles, so that the release falls into a later cycle than the press.
    vidx = start_vidx(events=[*CENTRED, light_button(1, after=0.3), light_button(0, after=0.5)])
    vidx.wait_for(lambda: any(f.light != (0, 0) for f in vidx.frames()), "light")
    lights = [f.light for f in vidx.wait_for_frames(len(vidx.frames()) + 10)]
    assert set(lights[lights.index((255, 255)):]) == {(255, 255)}


@pytest.mark.req("REQ-LGT-02")
def test_presses_before_the_first_cycle_count_as_one(start_vidx):
    presses = [light_button(1), light_button(0), light_button(1), light_button(0)]
    frames = start_vidx(events=[*presses, *CENTRED]).wait_for_frames(4)
    assert [f.light for f in frames] == [(0, 0)] + [(255, 255)] * 3


@pytest.mark.req("REQ-DMX-01", "REQ-DMX-02")
def test_start_address_shifts_the_fixture_in_a_full_universe(start_vidx):
    vidx = start_vidx("--dmx-address", "20", events=[*CENTRED, light_button(1)])
    frames = vidx.wait_for_frames(4)
    assert {(f.channel, len(f.values)) for f in frames} == {(1, 512)}
    assert frames[-1].fixture(20) == [127, 0, 127, 0, 127, 0, 0, 255, 0, 0, 0, 0, 255]
    assert set(frames[-1].values[:19] + frames[-1].values[32:]) == {0}


@pytest.mark.req("REQ-DMX-07")
def test_cycle_time(start_vidx):
    frames = start_vidx(events=CENTRED).wait_for_frames(17)[1:]
    gaps = [b.time - a.time for a, b in zip(frames, frames[1:], strict=False)]
    assert min(gaps) >= 0.099
    assert median(gaps) < 0.15


@pytest.mark.req("REQ-SYS-02")
@pytest.mark.parametrize("args", [("--dmx-address", "0"), ("--dmx-address", "501"), ("--fixture", "unknown"),
                                  ("--dmx-address", "ten")])
def test_invalid_arguments_end_the_program_before_hardware_is_opened(start_vidx, args):
    vidx = start_vidx(*args)
    assert vidx.process.wait(timeout=10) == 2
    assert not vidx.log_path.exists()
