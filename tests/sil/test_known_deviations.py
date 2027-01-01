"""Wanted behaviour that VIDX does not have yet, see "Known deviations" in specs/001-baseline.md.

Each test fails today. strict=True turns the run red as soon as one passes, so that the mark is
removed together with the fix. raises=AssertionError keeps errors in the simulation visible.
"""

import signal
import subprocess
import time

import pytest
from test_baseline import CENTRE, CENTRED, light_button, pan, tilt


def deviation(number):
    return pytest.mark.xfail(strict=True, raises=AssertionError, reason=f"DEV-{number:02}")


def frames_after_controller_loss(start_vidx, *events):
    vidx = start_vidx(events=[*CENTRED, *events], controller_lost=True)
    vidx.wait_for(lambda: vidx.records("controller_lost"), "controller loss")
    count = len(vidx.frames())
    vidx.wait_for_frames(count + 15)
    return vidx.frames()[count:]


@deviation(1)
def test_lamp_stops_when_the_controller_disconnects(start_vidx):
    frames = frames_after_controller_loss(start_vidx, pan(157, after=0.2))
    assert len({f.pan for f in frames[-5:]}) == 1


@deviation(1)
def test_light_goes_off_when_the_controller_disconnects(start_vidx):
    frames = frames_after_controller_loss(start_vidx, light_button(1, after=0.2), light_button(0, after=0.3))
    assert frames[-1].light == (0, 0)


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
