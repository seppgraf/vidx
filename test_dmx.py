import multiprocessing as mp
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

import main
from dmx import DEFAULT_FIXTURE, FIXTURE_PROFILES, Fixture, MovingHeadState
from shared_state import Flag, SharedState

UKING = FIXTURE_PROFILES[DEFAULT_FIXTURE]


@pytest.mark.req("REQ-DMX-02", "REQ-DMX-04", "REQ-DMX-05")
def test_uking_serialization_at_last_valid_address():
    fixture = Fixture(UKING, address=500)
    frame = fixture.serialize(MovingHeadState(pan=0x1234, tilt=0xABCD, zoom=254, light_on=True))
    assert frame == [0] * 499 + [0x12, 0x34, 0xAB, 0xCD, 127, 254, 0, 255, 0, 0, 0, 0, 255]


@pytest.mark.parametrize("address", [0, 501])
@pytest.mark.req("REQ-DMX-03")
def test_fixture_rejects_out_of_range_addresses(address):
    with pytest.raises(ValueError, match="valid range 1-500"):
        Fixture(UKING, address)


@pytest.mark.req("REQ-DMX-02")
def test_fixture_accepts_another_channel_layout():
    class ZoomOnly:
        channel_count = 1
        startup_state = MovingHeadState(zoom=5)

        def encode(self, state):
            return bytes([state.zoom])

    fixture = Fixture(ZoomOnly(), address=512)
    assert fixture.startup_frame() == [0] * 511 + [5]
    assert fixture.serialize(MovingHeadState(zoom=255)) == [0] * 511 + [255]


@pytest.mark.req("REQ-DMX-01", "REQ-SYS-03", "REQ-MOV-10", "REQ-ZOM-07", "REQ-LGT-01", "REQ-LGT-02")
def test_dmx_loop_preserves_uking_startup_and_live_output(monkeypatch):
    class EndLoop(Exception):
        pass

    state = SharedState()
    for value in (127, 157):  # centred first, as spec 003 requires before any movement
        for control in ("pan", "tilt", "zoom"):
            state.set(control, value)
    state.set("light_toggle", 1)
    device = Mock()
    monkeypatch.setitem(sys.modules, "pyudmx",
                        SimpleNamespace(pyudmx=SimpleNamespace(uDMXDevice=lambda: device)))

    def advance_input(_):
        if device.send_multi_value.call_count == 3:
            raise EndLoop
        for control in ("pan", "tilt", "zoom"):
            state.set(control, 127)
        state.set("light_toggle", 1)

    monkeypatch.setattr(main, "sleep", advance_input)
    with pytest.raises(EndLoop):
        main.dmx_process(state, Fixture(UKING), Flag(), mp.Value("d", 0))

    sent = [call.args for call in device.send_multi_value.call_args_list]
    assert sent == [
        (1, [127, 127, 127, 127, 127] + [0] * 507),
        (1, [127, 20, 126, 235, 127, 4, 0, 255, 0, 0, 0, 0, 255] + [0] * 499),
        (1, [127, 20, 126, 235, 127, 4] + [0] * 506),
    ]
