import multiprocessing as mp
import pytest
from shared_state import (ARRAY_SIZE, ControllerState, SharedState, deserialize,
                          serialize)


def test_round_trip():
    s = ControllerState(abs_y=10, abs_z=200, btn_east=1, btn_tl=1)
    assert deserialize(serialize(s)) == s


def test_clamps_and_size():
    raw = serialize(ControllerState(abs_y=999, abs_z=-5, btn_south=7))
    assert len(raw) == ARRAY_SIZE
    assert (raw[0], raw[1], raw[4]) == (255, 0, 1)


def test_deserialize_too_short():
    with pytest.raises(ValueError):
        deserialize([0])


def test_latch_consume():
    st = SharedState()
    st.set("btn_tl", 1)
    st.set("btn_tl", 0)  # release does not clear a latch
    assert st.read().btn_tl == 1
    assert st.consume("btn_tl") is True
    assert st.consume("btn_tl") is False
    with pytest.raises(ValueError):
        st.consume("abs_y")


def _writer(st):
    st.set("abs_ry", 42)


def test_cross_process():
    st = SharedState()
    p = mp.Process(target=_writer, args=(st,))
    p.start()
    p.join()
    assert st.read().abs_ry == 42
