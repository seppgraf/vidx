import multiprocessing as mp

import pytest

from shared_state import ARRAY_SIZE, ControllerState, SharedState, deserialize, serialize


def test_round_trip():
    s = ControllerState(tilt=10, pan=200, action_2=1, light_toggle=1)
    assert deserialize(serialize(s)) == s


@pytest.mark.req("REQ-STA-01")
def test_clamps_and_size():
    raw = serialize(ControllerState(tilt=999, pan=-5, action_1=7))
    assert len(raw) == ARRAY_SIZE
    assert (raw[0], raw[1], raw[4]) == (255, 0, 1)


def test_deserialize_too_short():
    with pytest.raises(ValueError):
        deserialize([0])


@pytest.mark.req("REQ-STA-03", "REQ-STA-04")
def test_latch_consume():
    st = SharedState()
    st.set("light_toggle", 1)
    st.set("light_toggle", 0)  # release does not clear a latch
    assert st.read().light_toggle == 1
    assert st.consume("light_toggle") is True
    assert st.consume("light_toggle") is False
    with pytest.raises(ValueError):
        st.consume("tilt")


def _writer(st):
    st.set("zoom", 42)


@pytest.mark.req("REQ-STA-05")
def test_cross_process():
    st = SharedState()
    p = mp.Process(target=_writer, args=(st,))
    p.start()
    p.join()
    assert st.read().zoom == 42


def test_fake_source_drives_state():
    from inputs import create_source
    st = SharedState()
    create_source("fake", events=[("pan", 200), ("light_toggle", 1)]).run(st)
    snap = st.read()
    assert (snap.pan, snap.light_toggle) == (200, 1)


def test_evdev_translate_and_factory():
    from inputs import EvdevSource, create_source
    assert EvdevSource.translate(3, 1) == "tilt"
    assert EvdevSource.translate(1, 310) == "light_toggle"
    assert EvdevSource.translate(3, 99) is None
    assert create_source("evdev", device_path="/x").device_path == "/x"
    with pytest.raises(ValueError):
        create_source("nope")
