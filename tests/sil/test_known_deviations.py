"""Wanted behaviour that VIDX does not have yet, see "Known deviations" in specs/001-baseline.md.

Each marked test fails today. strict=True turns the run red as soon as one passes, so that the mark is
removed together with the fix. raises=AssertionError keeps errors in the simulation visible.
"""

import os
import signal
import subprocess
import time
from statistics import median

import pytest
from test_baseline import CENTRE, CENTRED, light_button, pan, tilt, zoom


def deviation(number):
    return pytest.mark.xfail(strict=True, raises=AssertionError, reason=f"DEV-{number:02}")


def lose_controller(start_vidx, *events, how="device gone"):
    vidx = start_vidx(events=[*CENTRED, *events], controller_lost=how)
    vidx.wait_for(lambda: vidx.records("controller_lost"), "controller loss")
    return frames_around(vidx, vidx.records("controller_lost")[0]["time"])


def frames_around(vidx, lost):
    """Return the last frame before the loss and what the lamp receives from 0.3 s after it.

    The lamp keeps the last frame until the next one, so the frame in force at the limit counts too.
    """
    vidx.wait_for(lambda: len([f for f in vidx.frames() if f.time > lost + 0.3]) >= 10,
                  "10 frames after the time limit")
    frames = vidx.frames()
    in_force = [f for f in frames if f.time <= lost + 0.3][-1]
    return [f for f in frames if f.time <= lost][-1], [in_force, *(f for f in frames if f.time > lost + 0.3)]


MOVING = (pan(157), tilt(97), zoom(157))


def assert_position_held(before, after):
    assert len({(f.pan, f.tilt, f.zoom) for f in after}) == 1
    # It holds where it was: at most four more cycles of 20.1 steps, or 4 for zoom.
    assert 0 <= after[0].pan - before.pan <= 84
    assert 0 <= after[0].tilt - before.tilt <= 84
    assert 0 <= after[0].zoom - before.zoom <= 16


@pytest.mark.req("REQ-STP-01", "REQ-STP-05")
@deviation(1)
def test_lamp_stops_when_the_controller_disconnects(start_vidx):
    assert_position_held(*lose_controller(start_vidx, *MOVING, pan(157, after=0.5)))


@pytest.mark.req("REQ-STP-02")
@deviation(1)
def test_light_goes_off_when_the_controller_disconnects(start_vidx):
    before, after = lose_controller(start_vidx, light_button(1), light_button(0, after=0.5))
    assert before.light == (255, 255)
    assert {f.light for f in after} == {(0, 0)}


@pytest.mark.req("REQ-STP-03")
@deviation(1)
def test_press_just_before_the_loss_does_not_leave_the_light_on(start_vidx):
    before, after = lose_controller(start_vidx, pan(CENTRE, after=0.5), light_button(1))
    assert before.light == (0, 0)
    assert {f.light for f in after} == {(0, 0)}


@pytest.mark.req("REQ-STP-04")
def test_output_continues_after_the_controller_disconnects(start_vidx):
    _, after = lose_controller(start_vidx, pan(CENTRE, after=0.3))
    assert all(f.channel == 1 and len(f.values) == 512 for f in after)
    gaps = [b.time - a.time for a, b in zip(after, after[1:], strict=False)]
    assert min(gaps) >= 0.099
    assert median(gaps) < 0.15
    assert max(gaps) < 0.5


@pytest.mark.req("REQ-STP-06")
@deviation(1)
@pytest.mark.parametrize("how", ["killed", "read loop returns", "other error"])
def test_end_of_the_input_process_counts_as_controller_loss(start_vidx, how):
    events = (light_button(1), *MOVING)
    if how == "killed":
        vidx = start_vidx(events=[*CENTRED, *events])
        vidx.wait_for_frames(5)
        os.kill(vidx.records("controller_open")[0]["pid"], signal.SIGKILL)
        before, after = frames_around(vidx, time.monotonic())
    else:
        before, after = lose_controller(start_vidx, *events, pan(157, after=0.5), how=how)
    assert before.light == (255, 255)
    assert_position_held(before, after)
    assert {f.light for f in after} == {(0, 0)}


@pytest.mark.req("REQ-STP-08")
@deviation(1)
def test_controller_lost_while_the_adapter_opens(start_vidx):
    vidx = start_vidx(events=[*CENTRED, light_button(1), *MOVING], controller_lost="device gone",
                      adapter_delay=1.0)
    startup, *frames = vidx.wait_for_frames(6)
    assert startup.time - vidx.records("controller_lost")[0]["time"] > 0.3
    assert {(f.pan, f.tilt, f.zoom, f.light) for f in frames} == {(0x7F00, 0x7F00, 0, (0, 0))}


@pytest.mark.req("REQ-STP-07")
def test_silent_controller_does_not_count_as_lost(start_vidx):
    vidx = start_vidx(events=[*CENTRED, light_button(1), pan(157)])
    frames = vidx.wait_for_frames(30)[-5:]
    assert all(20 <= b.pan - a.pan <= 21 for a, b in zip(frames, frames[1:], strict=False))
    assert {f.light for f in frames} == {(255, 255)}


@deviation(2)
def test_program_ends_with_an_error_when_the_adapter_is_missing(start_vidx):
    vidx = start_vidx(events=CENTRED, adapter=False)
    vidx.wait_for(lambda: vidx.records("adapter_open"), "adapter access")
    try:
        code = vidx.process.wait(timeout=2)
    except subprocess.TimeoutExpired:
        code = None
    assert code not in (None, 0)


@deviation(4)
def test_control_starts_with_a_stick_held_at_its_limit(start_vidx):
    vidx = start_vidx(events=[tilt(CENTRE), pan(0), pan(0, after=1.0), pan(CENTRE)])
    frames = vidx.wait_for_frames(3)
    assert frames[1].time - frames[0].time < 0.5


@deviation(5)
def test_lamp_does_not_jump_after_the_startup_frame(start_vidx):
    startup, first = start_vidx(events=CENTRED).wait_for_frames(2)[:2]
    assert (first.pan, first.tilt) == (startup.pan, startup.tilt)


@deviation(6)
def test_adapter_is_closed_on_termination(start_vidx):
    vidx = start_vidx(events=CENTRED)
    vidx.wait_for_frames(3)
    vidx.process.send_signal(signal.SIGTERM)
    vidx.process.wait(timeout=5)
    assert vidx.records("adapter_close")


@deviation(6)
def test_output_stops_when_the_main_process_is_terminated(start_vidx):
    vidx = start_vidx(events=CENTRED)
    vidx.wait_for_frames(3)
    vidx.process.send_signal(signal.SIGTERM)
    vidx.process.wait(timeout=5)
    time.sleep(0.5)
    count = len(vidx.frames())
    time.sleep(0.5)
    assert len(vidx.frames()) == count
