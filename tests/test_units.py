"""Unit tests for the specs."""

import multiprocessing as mp
import sys
import threading
import time
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

import dmx_output
import main
from dmx import DEFAULT_FIXTURE, FIXTURE_PROFILES, Fixture, MovingHeadState
from inputs import EvdevSource, create_source
from shared_state import ControllerState, Flag, SharedState

EV_KEY, EV_ABS = 1, 3
AXES = {0: "pan", 1: "tilt", 4: "zoom", 5: "aux_axis"}
KEYS = {304: "action_1", 305: "action_2", 307: "action_3", 308: "action_4",
        310: "light_toggle", 311: "effect_toggle"}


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
        def __init__(self, target, args, daemon):
            started.append(args)

        def start(self): pass

    monkeypatch.setattr(main.mp, "Process", Process)
    monkeypatch.setattr(main, "supervise", lambda *_: None)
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
        main.dmx_process(state, Fixture(FIXTURE_PROFILES[DEFAULT_FIXTURE]), Flag(), mp.Value("d", 0))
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

    state, go, locked, controller_lost = SharedState(), mp.Event(), mp.Event(), Flag()
    for name, value in (("pan", 127), ("tilt", 127), ("pan", 157), ("light_toggle", 1)):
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
            main.dmx_process(state, Fixture(FIXTURE_PROFILES[DEFAULT_FIXTURE]), controller_lost,
                             mp.Value("d", 0))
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


@pytest.mark.req("REQ-RST-01")
def test_changes_of_one_report_are_written_together():
    state = SharedState()
    state.update([("pan", 157), ("tilt", 127)])
    state.update([("pan", 127), ("tilt", 157), ("light_toggle", 1), ("light_toggle", 0)])
    assert state.read() == ControllerState(pan=127, tilt=157, light_toggle=1)  # stick_centred is not set


@pytest.mark.req("REQ-OUT-02")
def test_hold_restarted_while_the_state_is_locked_ignores_earlier_centring():
    state = SharedState()
    hold = main.CentringHold(state)
    state.update([("pan", 127), ("tilt", 127), ("zoom", 127)])
    state.update([("pan", 157), ("zoom", 157)])
    release, locked = threading.Event(), threading.Event()

    def take_the_lock():
        with state.array.get_lock():
            locked.set()
            release.wait(5)

    thread = threading.Thread(target=take_the_lock)
    thread.start()
    assert locked.wait(5)
    hold.restart()
    release.set()
    thread.join()
    hold.update()
    assert not hold.stick_free and not hold.zoom_free
    state.update([("pan", 127), ("zoom", 127)])
    hold.update()
    assert hold.stick_free and hold.zoom_free


class FakeTime:
    """Time that passes only in sleep, and a system time that jumps back an hour with every look at it."""

    def __init__(self, monkeypatch):
        self.now, self.system_time = 1000.0, 1e9
        for module in (time, main, dmx_output):
            monkeypatch.setattr(module, "monotonic", lambda: self.now)
            monkeypatch.setattr(module, "sleep", self.sleep)
        monkeypatch.setattr(time, "time", self.look_at_system_time)

    def sleep(self, seconds):
        self.now += seconds

    def look_at_system_time(self):
        self.system_time -= 3600
        return self.system_time


@pytest.mark.req("REQ-OUT-02")
@pytest.mark.parametrize("failures, long", [(0, False), (6, False), (7, True)])
def test_length_of_an_interruption_does_not_depend_on_the_system_time(monkeypatch, failures, long):
    clock = FakeTime(monkeypatch)
    device = Mock()
    monkeypatch.setitem(sys.modules, "pyudmx",
                        SimpleNamespace(pyudmx=SimpleNamespace(uDMXDevice=lambda: device)))
    deadline = mp.Value("d", 0)
    output = dmx_output.DmxOutput(deadline)
    assert output.send(lambda: [0] * 512) is False
    device.send_multi_value.side_effect = [OSError("unplugged")] * failures + [512]
    assert output.send(lambda: [0] * 512) is long  # 0.3 s for each failure
    assert deadline.value == clock.now + 5


@pytest.mark.req("REQ-OUT-02")
def test_no_step_after_the_dmx_process_stood_still(monkeypatch):
    class EndLoop(Exception):
        pass

    state = SharedState()
    state.update([("pan", 127), ("tilt", 127), ("zoom", 127)])
    state.update([("pan", 157), ("tilt", 157), ("zoom", 157)])
    clock = FakeTime(monkeypatch)
    device = Mock()
    monkeypatch.setitem(sys.modules, "pyudmx",
                        SimpleNamespace(pyudmx=SimpleNamespace(uDMXDevice=lambda: device)))

    def between_cycles(seconds):
        cycles = device.send_multi_value.call_count - 1  # without the startup frame
        clock.sleep(2.1 if cycles == 3 else seconds)
        if cycles == 6:
            raise EndLoop

    monkeypatch.setattr(main, "sleep", between_cycles)
    with pytest.raises(EndLoop):
        main.dmx_process(state, Fixture(FIXTURE_PROFILES[DEFAULT_FIXTURE]), Flag(), mp.Value("d", 0))
    positions = [call.args[1][:6] for call in device.send_multi_value.call_args_list][1:]
    assert positions[0] != positions[1] != positions[2]
    assert positions[2:] == [positions[2]] * 4
