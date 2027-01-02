"""Unit tests for the specs."""

import multiprocessing as mp
import sys
import threading
import time
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

import main
from dmx import DEFAULT_FIXTURE, FIXTURE_PROFILES, Fixture, MovingHeadState
from inputs import EvdevSource, create_source
from shared_state import ControllerState, SharedState

EV_KEY, EV_ABS = 1, 3
AXES = {0: "pan", 1: "tilt", 4: "zoom", 5: "aux_axis"}
KEYS = {304: "action_1", 305: "action_2", 307: "action_3", 308: "action_4",
        310: "light_toggle", 311: "effect_toggle"}


def centred_state():
    """Spec 003 allows movement only after the axes were centred once."""
    state = SharedState()
    for name in ("pan", "tilt", "zoom"):
        state.set(name, 127)
    return state


def run_dmx_loop(monkeypatch, state, waits, on_wait=lambda number: None):
    """Run the DMX loop for a number of waits without real time. Return the frames after the startup frame."""
    class EndLoop(Exception):
        pass

    device = Mock()
    monkeypatch.setitem(sys.modules, "pyudmx",
                        SimpleNamespace(pyudmx=SimpleNamespace(uDMXDevice=lambda: device)))
    passed = 0

    def wait(_):
        nonlocal passed
        passed += 1
        if passed == waits:
            raise EndLoop
        on_wait(passed)

    monkeypatch.setattr(main, "sleep", wait)
    with pytest.raises(EndLoop):
        main.dmx_process(state, Fixture(FIXTURE_PROFILES[DEFAULT_FIXTURE]), mp.Event())
    return [call.args[1] for call in device.send_multi_value.call_args_list][1:]


@pytest.mark.req("REQ-INP-01", "REQ-INP-02", "REQ-INP-03")
def test_every_event_code_maps_as_specified_or_is_ignored():
    codes = range(0x300)
    assert {c: n for c in codes if (n := EvdevSource.translate(EV_ABS, c))} == AXES
    assert {c: n for c in codes if (n := EvdevSource.translate(EV_KEY, c))} == KEYS
    for other_type in (0, 2, 4, 17, 21):
        assert not any(EvdevSource.translate(other_type, c) for c in codes)


@pytest.mark.req("REQ-INP-05")
def test_unknown_source_error_lists_the_available_ones():
    with pytest.raises(ValueError, match=r"nope.*evdev.*fake"):
        create_source("nope")


AXIS_CASES = [(-1, 0), (0, 0), (1, 1), (254, 254), (255, 255), (256, 255)]
BUTTON_CASES = [(-1, 0), (0, 0), (1, 1), (2, 1)]


@pytest.mark.req("REQ-STA-01")
@pytest.mark.parametrize("name, value, stored", [
    *((name, *case) for name in AXES.values() for case in AXIS_CASES),
    *((name, *case) for name in KEYS.values() for case in BUTTON_CASES),
])
def test_values_are_limited_and_reach_only_their_own_control(name, value, stored):
    state = SharedState()
    if name not in ("light_toggle", "effect_toggle"):  # the value 0 would leave a pending press as it is
        state.set(name, 1 - stored if stored < 2 else 100)  # so that a stored 0 is visible
    state.set(name, value)
    assert state.read() == ControllerState(**{name: stored})


@pytest.mark.req("REQ-STA-02")
def test_reader_waits_for_a_write_in_progress():
    state = SharedState()
    result = []
    reader = threading.Thread(target=lambda: result.append(state.read()), daemon=True)
    with state.array.get_lock():
        state.array[0] = 10
        reader.start()
        reader.join(0.2)
        assert not result
        state.array[1] = 20
    reader.join(5)
    assert result == [ControllerState(tilt=10, pan=20)]


@pytest.mark.req("REQ-STA-03", "REQ-STA-04")
@pytest.mark.parametrize("name", ["light_toggle", "effect_toggle"])
def test_press_stays_pending_until_consumed_once(name):
    state = SharedState()
    assert state.consume(name) is False
    state.set(name, 1)
    state.set(name, 0)
    assert state.consume(name) is True
    assert state.consume(name) is False


@pytest.mark.req("REQ-MOV-01", "REQ-MOV-02", "REQ-MOV-03", "REQ-MOV-08")
def test_step_for_every_axis_value():
    for value in range(256):
        moved = main.move_axis(30000.0, main.axis_distance(value)) - 30000.0
        if 117 <= value <= 137:
            assert moved == 0, value
        elif value > 137:
            assert moved == pytest.approx((value - 137) ** 2 * 0.05 + 0.1), value
        else:
            assert moved == pytest.approx(-((117 - value) ** 2 * 0.05 + 0.1)), value


@pytest.mark.req("REQ-MOV-09")
def test_position_stops_at_both_limits():
    assert main.move_axis(65535 - 1.0, 118) == 65535
    assert main.move_axis(65535, 118) == 65535
    assert main.move_axis(1.0, -117) == 0
    assert main.move_axis(0, -117) == 0


@pytest.mark.req("REQ-MOV-08")
@pytest.mark.parametrize("axis, value, direction", [
    pytest.param("pan", 138, 1, id="pan, first value above the dead zone"),
    pytest.param("pan", 116, -1, id="pan, first value below the dead zone"),
    pytest.param("tilt", 138, -1, id="tilt, first value above the dead zone"),
    pytest.param("tilt", 116, 1, id="tilt, first value below the dead zone"),
])
def test_slowest_movement_adds_up_over_the_cycles(monkeypatch, axis, value, direction):
    state = centred_state()
    state.set(axis, value)
    frames = run_dmx_loop(monkeypatch, state, waits=10)
    first = 0 if axis == "pan" else 2
    # A deflection of 1 moves 1² × 0.05 + 0.1 = 0.15 per cycle.
    assert [f[first] * 256 + f[first + 1] for f in frames] == [
        int(0x7F00 + direction * 0.15 * cycle) for cycle in range(1, 11)]


@pytest.mark.req("REQ-ZOM-02", "REQ-ZOM-03", "REQ-ZOM-04", "REQ-ZOM-05")
@pytest.mark.parametrize("value, step", [
    pytest.param(0, -23, id="lower end of the axis"),
    pytest.param(112, -1, id="last value that decreases"),
    pytest.param(113, 0, id="below the dead zone, step too small"),
    pytest.param(116, 0, id="first value below the dead zone"),
    pytest.param(117, 0, id="lower limit of the dead zone"),
    pytest.param(127, 0, id="centre"),
    pytest.param(137, 0, id="upper limit of the dead zone"),
    pytest.param(138, 0, id="first value above the dead zone"),
    pytest.param(141, 0, id="above the dead zone, step too small"),
    pytest.param(142, 1, id="first value that increases"),
    pytest.param(255, 23, id="upper end of the axis"),
])
def test_zoom_step_in_each_class(monkeypatch, value, step):
    state = centred_state()
    state.set("zoom", 255)

    def after_four_cycles(number):
        if number == 4:  # zoom is now at 4 × 23, away from both of its limits
            state.set("zoom", value)

    frames = run_dmx_loop(monkeypatch, state, waits=6, on_wait=after_four_cycles)
    assert [f[5] for f in frames] == [23, 46, 69, 92, 92 + step, 92 + 2 * step]


@pytest.mark.req("REQ-SYS-04")
@pytest.mark.parametrize("pan, tilt, begins", [
    pytest.param(0, 0, False, id="both 0"),
    pytest.param(1, 0, False, id="only pan"),
    pytest.param(0, 1, False, id="only tilt"),
    pytest.param(1, 1, True, id="both at the first value that counts"),
])
def test_control_begins_only_with_pan_and_tilt(monkeypatch, pan, tilt, begins):
    state = SharedState()
    state.write(ControllerState(pan=pan, tilt=tilt))
    assert len(run_dmx_loop(monkeypatch, state, waits=3)) == (3 if begins else 0)


@pytest.mark.req("REQ-DMX-06")
@pytest.mark.parametrize("length", [1, 3])
def test_profile_with_wrong_output_length_is_rejected(length):
    class Broken:
        channel_count = 2
        startup_state = MovingHeadState()

        def encode(self, state):
            return bytes(length)

    with pytest.raises(ValueError, match="declared channel count"):
        Fixture(Broken()).serialize(MovingHeadState())


@pytest.mark.req("REQ-SYS-01")
@pytest.mark.parametrize("args, address", [
    ([], 1),
    (["--fixture", "uking-zq02356", "--dmx-address", "20"], 20),
])
def test_command_line_selects_fixture_and_address(monkeypatch, args, address):
    started = []

    class Process:
        def __init__(self, target, args):
            started.append(args)

        def start(self): pass

        def join(self): pass

    monkeypatch.setattr(main.mp, "Process", Process)
    monkeypatch.setattr("sys.argv", ["main.py", *args])
    main.main()
    assert started[1][1] == Fixture(FIXTURE_PROFILES[DEFAULT_FIXTURE], address)


@pytest.mark.req("REQ-LGT-02")
def test_several_presses_in_one_cycle_switch_the_light_once(monkeypatch):
    class EndLoop(Exception):
        pass

    state = SharedState()
    state.set("pan", 127)
    state.set("tilt", 127)
    device = Mock()
    monkeypatch.setitem(sys.modules, "pyudmx",
                        SimpleNamespace(pyudmx=SimpleNamespace(uDMXDevice=lambda: device)))

    def between_cycles(_):
        cycles = device.send_multi_value.call_count - 1  # without the startup frame
        if cycles == 3:
            raise EndLoop
        if cycles == 1:
            for value in (1, 0, 1, 0):
                state.set("light_toggle", value)

    monkeypatch.setattr(main, "sleep", between_cycles)
    with pytest.raises(EndLoop):
        main.dmx_process(state, Fixture(FIXTURE_PROFILES[DEFAULT_FIXTURE]), mp.Event())
    dimmer = [call.args[1][7] for call in device.send_multi_value.call_args_list]
    assert dimmer == [0, 0, 255, 255]


def _take_the_lock(state, go, locked):
    go.wait()
    state.array.get_lock().acquire()
    locked.set()
    time.sleep(60)


@pytest.mark.req("REQ-STP-09")
@pytest.mark.parametrize("locked_before", ["read", "consume"])
def test_input_process_killed_while_writing_does_not_block_the_dmx_loop(monkeypatch, locked_before):
    class EndLoop(Exception):
        pass

    state, go, locked, controller_lost = SharedState(), mp.Event(), mp.Event(), mp.Event()
    for name, value in (("pan", 157), ("tilt", 127), ("light_toggle", 1)):
        state.set(name, value)
    writer = mp.Process(target=_take_the_lock, args=(state, go, locked), daemon=True)
    writer.start()
    device = Mock()
    monkeypatch.setitem(sys.modules, "pyudmx",
                        SimpleNamespace(pyudmx=SimpleNamespace(uDMXDevice=lambda: device)))

    durations = []
    cycle_start = time.monotonic()

    def cycles_sent():
        return device.send_multi_value.call_count - 1  # without the startup frame

    def kill_writer_while_it_holds_the_lock():
        go.set()
        assert locked.wait(5)
        writer.kill()
        writer.join()

    read = state.read

    def read_then_lock(timeout):
        nonlocal cycle_start
        snapshot = read(timeout)
        if locked_before == "consume" and cycles_sent() == 3:
            kill_writer_while_it_holds_the_lock()
            cycle_start = time.monotonic()  # the work of the test does not count
        return snapshot

    monkeypatch.setattr(state, "read", read_then_lock)

    def between_cycles(_):
        nonlocal cycle_start
        durations.append(time.monotonic() - cycle_start)
        cycles = cycles_sent()
        if locked_before == "read" and cycles == 3:
            kill_writer_while_it_holds_the_lock()
        if cycles == 5:  # the main process notices the loss a little later
            controller_lost.set()
        if cycles == 8:
            raise EndLoop
        cycle_start = time.monotonic()

    def run():
        with pytest.raises(EndLoop):
            main.dmx_process(state, Fixture(FIXTURE_PROFILES[DEFAULT_FIXTURE]), controller_lost)
        finished.set()

    monkeypatch.setattr(main, "sleep", between_cycles)
    finished = threading.Event()
    threading.Thread(target=run, daemon=True).start()
    assert finished.wait(10), "the DMX loop is blocked"
    # With the real wait of 0.1 s after each cycle, this keeps the reaction within 0.3 s.
    assert max(durations) < 0.2
    frames = [call.args[1] for call in device.send_multi_value.call_args_list][1:]
    pan = [f[0] * 256 + f[1] for f in frames]
    assert pan[0] < pan[1] < pan[2] and set(pan[3:]) == {pan[2]}
    assert [f[7] for f in frames] == [255] * 5 + [0] * 3
