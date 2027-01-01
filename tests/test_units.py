"""Unit tests for specs/001-baseline.md."""

import sys
import threading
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
        main.dmx_process(state, Fixture(FIXTURE_PROFILES[DEFAULT_FIXTURE]))
    dimmer = [call.args[1][7] for call in device.send_multi_value.call_args_list]
    assert dimmer == [0, 0, 255, 255]
