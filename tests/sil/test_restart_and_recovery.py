"""Behaviour after a start and after DMX failures, from specs/003-restart-and-recovery.md.

The tests marked `not_implemented` fail today. strict=True turns the run red as soon as one passes, so
that the mark is removed together with the change.
"""

import os
import re
import signal
import time
from pathlib import Path

import pytest
from test_baseline import CENTRE, CENTRED, light_button, pan, tilt, zoom

not_implemented = pytest.mark.xfail(strict=True, raises=AssertionError, reason="spec 003 not implemented")

START = 0x7F00
ENDING = re.compile(r"Ending: *\w+")  # with a reason


def running(pid):
    """Whether a process exists. One that has ended but was not collected yet does not count."""
    try:
        return Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0] != "Z"
    except FileNotFoundError:
        return False


def input_pid(vidx):
    return vidx.records("controller_open")[0]["pid"]


def dmx_pid(vidx):
    return vidx.records("adapter_opening")[0]["pid"]


def read_lines(vidx, printed):
    """Add the complete lines that were printed since the last call, with the time now."""
    for number, line in enumerate(vidx.output().split("\n")[:-1]):
        printed.setdefault(number, (time.monotonic(), line))


def around_outage(vidx, seconds_after):
    """Return the frames before the outage and those after it, once the time after it has passed."""
    vidx.wait_for(lambda: vidx.records("outage"), "outage")
    began = vidx.records("outage")[0]["time"]
    time.sleep(seconds_after)
    frames = vidx.frames()
    return [f for f in frames if f.time < began], [f for f in frames if f.time > began]


@not_implemented
@pytest.mark.req("REQ-RST-01")
@pytest.mark.parametrize("held, centred", [
    ((pan(157), tilt(CENTRE)), pan(CENTRE, after=1.0)),
    ((pan(CENTRE), tilt(157)), tilt(CENTRE, after=1.0)),
    # Just outside and just inside the dead zone of 117 to 137
    ((pan(116), tilt(137)), pan(117, after=1.0)),
    ((pan(117), tilt(138)), tilt(137, after=1.0)),
])
def test_deflected_stick_moves_nothing_until_it_was_centred(start_vidx, held, centred):
    # The stick is centred only for a moment, much shorter than a cycle.
    vidx = start_vidx(initial={axis: value for _, _, axis, value in held},
                      events=[*held, centred, pan(157), tilt(157)])
    frames = vidx.wait_for_frames(20)
    assert {(f.pan, f.tilt) for f in frames[1:8]} == {(START, START)}
    assert frames[-1].pan > START and frames[-1].tilt < START


@not_implemented
@pytest.mark.req("REQ-RST-01")
def test_axes_centred_one_after_the_other_do_not_count(start_vidx):
    vidx = start_vidx(initial={0: 157, 1: 157},
                      events=[pan(157), tilt(157), pan(CENTRE, after=0.5), pan(157, after=0.3),
                              tilt(CENTRE, after=0.3), tilt(157, after=0.3)])
    frames = vidx.wait_for_frames(22)
    assert {(f.pan, f.tilt) for f in frames[1:]} == {(START, START)}


@not_implemented
@pytest.mark.req("REQ-RST-01")
def test_values_between_two_events_of_one_report_do_not_count(start_vidx):
    # The stick jumps past the centre. After the pan event alone, both values look centred.
    vidx = start_vidx(initial={0: 157, 1: CENTRE},
                      events=[pan(157), tilt(CENTRE), [pan(CENTRE, after=0.5), tilt(157)]])
    frames = vidx.wait_for_frames(15)
    assert {(f.pan, f.tilt) for f in frames[1:]} == {(START, START)}


@not_implemented
@pytest.mark.req("REQ-RST-02")
@pytest.mark.parametrize("held, centred", [(157, CENTRE), (116, 117), (138, 137)])
def test_deflected_zoom_axis_changes_nothing_until_it_was_centred(start_vidx, held, centred):
    # Zoom starts at 0, so only the change to 157 shows whether 116 has ended the hold.
    vidx = start_vidx(initial={0: CENTRE, 1: CENTRE, 4: held},
                      events=[zoom(held), pan(CENTRE), tilt(CENTRE), zoom(157, after=0.3),
                              zoom(centred, after=0.7), zoom(157)])
    frames = vidx.wait_for_frames(20)
    assert {f.zoom for f in frames[1:8]} == {0}
    assert frames[-1].zoom > 0


@not_implemented
@pytest.mark.req("REQ-RST-02")
def test_zoom_does_not_wait_for_the_stick_to_be_centred(start_vidx):
    vidx = start_vidx(initial={0: 157, 1: CENTRE, 4: CENTRE},
                      events=[pan(157), tilt(CENTRE), zoom(CENTRE), zoom(157, after=0.3)])
    frames = vidx.wait_for_frames(12)[1:]
    assert {(f.pan, f.tilt) for f in frames} == {(START, START)}
    assert frames[-1].zoom > 0


@pytest.mark.req("REQ-RST-03")
def test_light_can_be_switched_while_the_stick_is_deflected_after_a_start(start_vidx):
    vidx = start_vidx(initial={0: 157, 1: CENTRE},
                      events=[pan(157), tilt(CENTRE), light_button(1, after=0.3), light_button(0),
                              light_button(1, after=0.3), light_button(0)])
    lights = [f.light for f in vidx.wait_for_frames(12)]
    assert (255, 255) in lights
    assert lights[-1] == (0, 0)


@not_implemented
@pytest.mark.req("REQ-RST-04")
def test_stick_at_rest_counts_as_centred_without_an_event(start_vidx):
    vidx = start_vidx(initial={0: CENTRE, 1: CENTRE, 4: CENTRE}, events=[pan(157, after=0.5), zoom(157)])
    vidx.wait_for_frames(1)
    time.sleep(1.5)
    last = vidx.frames()[-1]
    assert last.pan > START and last.zoom > 0


@not_implemented
@pytest.mark.req("REQ-OUT-01", "REQ-OUT-02")
@pytest.mark.parametrize("failure, longest", [({"outage": (10, 0.2)}, 1.0), ({"timeout_at": 10}, 1.9)],
                         ids=["unplugged", "one USB timeout"])
def test_output_continues_after_a_short_outage(start_vidx, failure, longest):
    vidx = start_vidx(initial={0: CENTRE, 1: CENTRE, 4: CENTRE}, **failure,
                      events=[*CENTRED, light_button(1), pan(157), tilt(97)])
    before, after = around_outage(vidx, 2.5)
    assert len(after) >= 5
    assert after[0].time - before[-1].time < longest
    assert 0 <= after[0].pan - before[-1].pan <= 21
    assert 0 <= after[0].tilt - before[-1].tilt <= 21
    assert after[0].zoom == before[-1].zoom
    assert after[-1].pan > after[0].pan  # shorter than 2 s: no centring needed
    assert {f.light for f in after} == {(255, 255)}


@not_implemented
@pytest.mark.req("REQ-RST-01", "REQ-RST-02")
def test_short_outage_does_not_end_a_hold(start_vidx):
    vidx = start_vidx(initial={0: 157, 1: CENTRE, 4: 157},
                      events=[pan(157), tilt(CENTRE), zoom(157)], timeout_at=8)
    _, after = around_outage(vidx, 2.5)
    assert len(after) >= 5
    assert {(f.pan, f.tilt, f.zoom) for f in after} == {(START, START, 0)}


@not_implemented
@pytest.mark.req("REQ-OUT-02", "REQ-RST-03")
def test_stick_has_to_be_centred_again_after_a_long_outage(start_vidx):
    # The outage lasts from about 1 s to 4 s after the start, and the stick is centred at about 6 s.
    vidx = start_vidx(initial={0: CENTRE, 1: CENTRE, 4: CENTRE}, outage=(10, 3.0),
                      events=[*CENTRED, pan(157), zoom(157), light_button(1, after=4.7), light_button(0),
                              pan(CENTRE, after=1.6), zoom(CENTRE), pan(157), zoom(157)])
    before, after = around_outage(vidx, 6.5)
    assert after
    held = [f for f in after if f.time < after[0].time + 1.5]
    assert len({(f.pan, f.tilt, f.zoom) for f in held}) == 1
    assert 0 <= held[0].pan - before[-1].pan <= 21
    assert 0 <= held[0].zoom - before[-1].zoom <= 4
    assert held[-1].light == (255, 255)
    assert after[-1].pan > held[0].pan and after[-1].zoom > held[0].zoom


@not_implemented
@pytest.mark.req("REQ-OUT-02")
@pytest.mark.parametrize("axis, deflected_after, moves", [
    # Centred and deflected again during the outage, which lasts from about 1 s to 3.1 s after the start
    # (just over the limit of 2 s)
    (pan, 0.3, False),
    (tilt, 0.3, False),
    (zoom, 0.3, False),
    # At rest when the output returns, deflected only afterwards
    (pan, 3.0, True),
], ids=["pan during the outage", "tilt during the outage", "zoom during the outage", "at rest afterwards"])
def test_only_the_stick_position_after_a_long_outage_counts(start_vidx, axis, deflected_after, moves):
    vidx = start_vidx(initial={0: CENTRE, 1: CENTRE, 4: CENTRE}, outage=(10, 2.1),
                      events=[*CENTRED, axis(157), axis(CENTRE, after=2.0), axis(157, after=deflected_after)])
    before, after = around_outage(vidx, 5.5)
    assert len(after) >= 10
    values = [getattr(f, axis.__name__) for f in before + after]
    assert values[1] != values[len(before) - 1]  # the axis worked before the outage
    assert (values[-1] != values[len(before)]) == moves


@not_implemented
@pytest.mark.req("REQ-OUT-02")
def test_stick_has_to_be_centred_again_after_the_dmx_process_stood_still(start_vidx):
    vidx = start_vidx(initial={0: CENTRE, 1: CENTRE, 4: CENTRE}, events=[*CENTRED, pan(157)])
    vidx.wait_for_frames(5)
    os.kill(dmx_pid(vidx), signal.SIGSTOP)
    count = len(vidx.frames())
    time.sleep(2.1)
    os.kill(dmx_pid(vidx), signal.SIGCONT)
    after = vidx.wait_for_frames(count + 10)[count:]
    # The cycle that was under way when the process was stopped may still finish its step.
    assert len({f.pan for f in after[1:]}) == 1


@not_implemented
@pytest.mark.req("REQ-OUT-01")
@pytest.mark.parametrize("presses", [1, 2])
def test_presses_during_an_outage_count_as_one(start_vidx, presses):
    # The outage lasts from about 1 s to 3 s after the start.
    vidx = start_vidx(initial={0: CENTRE, 1: CENTRE, 4: CENTRE}, outage=(10, 2.0),
                      events=[*CENTRED, pan(CENTRE, after=1.7),
                              *[light_button(1, after=0.1), light_button(0, after=0.1)] * presses])
    before, after = around_outage(vidx, 3.5)
    assert before[-1].light == (0, 0)
    assert len(after) >= 5
    assert {f.light for f in after[2:]} == {(255, 255)}


@not_implemented
@pytest.mark.req("REQ-OUT-01")
def test_press_taken_in_the_cycle_that_fails_is_not_lost(start_vidx):
    vidx = start_vidx(initial={0: CENTRE, 1: CENTRE, 4: CENTRE}, outage=("light on", 0.5),
                      events=[*CENTRED, light_button(1, after=0.5), light_button(0)])
    before, after = around_outage(vidx, 2.0)
    assert {f.light for f in before} == {(0, 0)}
    assert len(after) >= 5
    assert {f.light for f in after} == {(255, 255)}


@not_implemented
@pytest.mark.req("REQ-OUT-06")
def test_controller_lost_during_an_outage(start_vidx):
    vidx = start_vidx(initial={0: CENTRE, 1: CENTRE, 4: CENTRE}, outage=(10, 2.0),
                      controller_lost="device gone",
                      events=[*CENTRED, light_button(1), pan(157), zoom(157), pan(157, after=1.5)])
    before, after = around_outage(vidx, 3.5)
    assert before[-1].light == (255, 255)
    assert after
    assert {f.light for f in after} == {(0, 0)}
    assert len({(f.pan, f.tilt, f.zoom) for f in after}) == 1
    # The cycle whose transmission failed may already have moved one step.
    assert 0 <= after[0].pan - before[-1].pan <= 21
    assert 0 <= after[0].zoom - before[-1].zoom <= 4


@not_implemented
@pytest.mark.req("REQ-OUT-01")
@pytest.mark.parametrize("failure", [
    {"late": (1.5, "not found")}, {"late": (1.5, "error")}, {"outage": (1, 1.5)},
], ids=["not found", "error", "startup frame fails"])
def test_adapter_that_works_only_shortly_after_the_start_is_used(start_vidx, failure):
    vidx = start_vidx(events=CENTRED, **failure)
    vidx.wait_for(lambda: vidx.records("adapter_open"), "adapter access")
    time.sleep(3)
    frames = vidx.frames()
    assert len(frames) >= 5
    assert frames[0].values[:5] == [127] * 5  # the startup frame comes first


@not_implemented
@pytest.mark.req("REQ-OUT-02")
def test_centring_before_a_late_adapter_appears_does_not_count(start_vidx):
    # Centred at the start, deflected at 1 s, adapter from 2.5 s, centred again at 4.5 s
    vidx = start_vidx(initial={0: CENTRE, 1: CENTRE, 4: CENTRE}, late=(2.5, "not found"),
                      events=[pan(157, after=1.0), pan(CENTRE, after=3.5), pan(157)])
    vidx.wait_for(lambda: vidx.records("controller_open"), "controller access")
    time.sleep(6)
    centred = [e["time"] for e in vidx.records("controller_event") if e["value"] == CENTRE]
    held = [f.pan for f in vidx.frames()[1:] if f.time < centred[0]]
    assert len(held) >= 5
    assert set(held) == {START}
    assert vidx.frames()[-1].pan > START


@not_implemented
@pytest.mark.req("REQ-OUT-03")
def test_waiting_for_the_stick_is_not_part_of_an_interruption(start_vidx):
    # Nothing is sent for 6 s because tilt is unknown. Then the first transmission fails.
    vidx = start_vidx(events=[pan(CENTRE), tilt(CENTRE, after=6.0)], outage=(2, 1.0))
    _, after = around_outage(vidx, 2.5)
    assert len(after) >= 5


@not_implemented
@pytest.mark.req("REQ-OUT-01", "REQ-OUT-03", "REQ-OUT-05", "REQ-SRV-03")
@pytest.mark.parametrize("failure",
                         [{"adapter": False}, {"adapter_delay": 60}, {"outage": (5, 60)}, {"hang_at": 5}],
                         ids=["missing at start", "opening hangs", "lost", "hanging"])
def test_program_ends_with_an_error_after_5_s_without_output(start_vidx, failure):
    vidx = start_vidx(events=CENTRED, **failure)
    vidx.wait_for(lambda: vidx.records("controller_open") and vidx.records("adapter_opening"), "start")
    if "outage" in failure or "hang_at" in failure:
        vidx.wait_for_frames(4)
    code = vidx.exit_code(timeout=8)
    ended = time.monotonic()
    assert code not in (None, 0, 2)
    last = vidx.frames()[-1].time if vidx.frames() else vidx.records("adapter_opening")[0]["time"]
    assert 4.9 <= ended - last <= 7.1
    assert not running(input_pid(vidx)) and not running(dmx_pid(vidx))
    assert ENDING.search(vidx.output())
    if "adapter" in failure or "outage" in failure:
        attempts = [r["time"] for r in vidx.records("adapter_open")]
        assert len(attempts) >= 9
        assert max(b - a for a, b in zip(attempts[1:], attempts[2:], strict=False)) < 0.6


@not_implemented
@pytest.mark.req("REQ-OUT-03", "REQ-OUT-05", "REQ-SRV-03")
@pytest.mark.parametrize("controller_lost", [False, "device gone"])
def test_program_ends_with_an_error_when_the_dmx_process_hangs_anywhere(start_vidx, controller_lost):
    vidx = start_vidx(events=CENTRED, controller_lost=controller_lost)
    vidx.wait_for_frames(5)
    os.kill(dmx_pid(vidx), signal.SIGSTOP)
    last = vidx.frames()[-1].time
    assert vidx.exit_code(timeout=8) not in (None, 0, 2)
    assert 4.9 <= time.monotonic() - last <= 7.1
    assert not running(input_pid(vidx)) and not running(dmx_pid(vidx))
    assert ENDING.search(vidx.output())


@not_implemented
@pytest.mark.req("REQ-OUT-04", "REQ-OUT-05")
@pytest.mark.parametrize("controller_lost", [False, "device gone"])
def test_program_ends_with_an_error_when_the_dmx_process_is_killed(start_vidx, controller_lost):
    vidx = start_vidx(events=CENTRED, controller_lost=controller_lost)
    vidx.wait_for_frames(5)
    os.kill(dmx_pid(vidx), signal.SIGKILL)
    assert vidx.exit_code(timeout=2) not in (None, 0, 2)
    assert not running(input_pid(vidx))


@not_implemented
@pytest.mark.req("REQ-SRV-03")
def test_messages_about_an_outage_appear_at_once(start_vidx):
    vidx = start_vidx(initial={0: 157, 1: CENTRE, 4: CENTRE}, outage=(15, 3.0),
                      events=[pan(157), tilt(CENTRE), zoom(CENTRE), pan(CENTRE, after=0.7),
                              pan(157), pan(CENTRE, after=5.6)])
    printed = {}  # line number -> (time at which it was there, text)
    deadline = time.monotonic() + 9
    while len(vidx.records("controller_event")) < 6 and time.monotonic() < deadline:
        time.sleep(0.02)
        read_lines(vidx, printed)
    for _ in range(25):
        time.sleep(0.02)
        read_lines(vidx, printed)
    expected = ["Waiting for the stick to be centred", "Movement enabled", "DMX output interrupted",
                "DMX output restored", "Waiting for the stick to be centred", "Movement enabled"]
    found = [(text, when) for when, line in printed.values()
             for text in dict.fromkeys(expected) if text in line]
    assert [text for text, _ in found] == expected
    outage = vidx.records("outage")[0]["time"]
    resumed = next(f.time for f in vidx.frames() if f.time > outage)
    centred = [e["time"] for e in vidx.records("controller_event") if (e["code"], e["value"]) == (0, CENTRE)]
    events = [vidx.frames()[1].time, centred[0], outage, resumed, resumed, centred[1]]
    delays = [when - event for (_, when), event in zip(found, events, strict=True)]
    assert -0.1 < min(delays) and max(delays) < 0.3, delays


@not_implemented
@pytest.mark.req("REQ-SRV-03")
def test_reason_is_printed_when_the_program_ends(start_vidx):
    vidx = start_vidx(events=CENTRED)
    vidx.wait_for_frames(2)
    os.kill(dmx_pid(vidx), signal.SIGKILL)
    vidx.exit_code(timeout=2)
    assert ENDING.search(vidx.output())
