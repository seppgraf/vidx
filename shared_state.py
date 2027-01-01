"""Structured (de)serialization of the flat multiprocessing array shared
between the input process and the DMX process."""
import ctypes
import multiprocessing as mp
from contextlib import contextmanager
from dataclasses import dataclass, fields

AXIS = "axis"      # continuous value, overwritten by the writer
BUTTON = "button"  # 0/1 level, overwritten by the writer
LATCH = "latch"    # set to 1 by the writer, consumed (cleared) by the reader


@dataclass
class ControllerState:
    tilt: int = 0
    pan: int = 0
    zoom: int = 0
    aux_axis: int = 0
    action_1: int = 0
    action_2: int = 0
    action_3: int = 0
    action_4: int = 0
    light_toggle: int = 0
    effect_toggle: int = 0


# name -> (slot index, kind, min, max). Single source of truth for the layout.
SCHEMA = {
    "tilt": (0, AXIS, 0, 255),
    "pan": (1, AXIS, 0, 255),
    "zoom": (2, AXIS, 0, 255),
    "aux_axis": (3, AXIS, 0, 255),
    "action_1": (4, BUTTON, 0, 1),
    "action_2": (5, BUTTON, 0, 1),
    "action_3": (6, BUTTON, 0, 1),
    "action_4": (7, BUTTON, 0, 1),
    "light_toggle": (8, LATCH, 0, 1),
    "effect_toggle": (9, LATCH, 0, 1),
}

ARRAY_SIZE = max(i for i, *_ in SCHEMA.values()) + 1

def _clamp(name, value):
    _, _, lo, hi = SCHEMA[name]
    return max(lo, min(hi, int(value)))


def serialize(state):
    """ControllerState -> flat list of ints ordered by slot index."""
    raw = [0] * ARRAY_SIZE
    for name, (idx, *_rest) in SCHEMA.items():
        raw[idx] = _clamp(name, getattr(state, name))
    return raw


def deserialize(raw):
    """Flat sequence of ints -> ControllerState."""
    if len(raw) < ARRAY_SIZE:
        raise ValueError(f"expected at least {ARRAY_SIZE} values, got {len(raw)}")
    return ControllerState(**{n: int(raw[i]) for n, (i, *_r) in SCHEMA.items()})


class SharedState:
    """Typed, lock-protected view over an mp.Array."""

    def __init__(self, array=None):
        self.array = array if array is not None else mp.Array(ctypes.c_int, ARRAY_SIZE)

    @contextmanager
    def _locked(self, timeout):
        """Hold the lock. A process killed while holding it never releases it."""
        lock = self.array.get_lock()
        if not lock.acquire(timeout=timeout):
            raise TimeoutError(f"shared state is still locked after {timeout} s")
        try:
            yield
        finally:
            lock.release()

    def read(self, timeout=None):
        """Return a consistent snapshot. Raises TimeoutError after `timeout` seconds; None waits forever."""
        with self._locked(timeout):
            return deserialize(self.array[:])

    def write(self, state):
        with self.array.get_lock():
            self.array[: ARRAY_SIZE] = serialize(state)

    def set(self, name, value):
        """Update a single field. Latch fields only latch on a truthy value."""
        idx, kind, *_ = SCHEMA[name]
        if kind == LATCH and not value:
            return
        with self.array.get_lock():
            self.array[idx] = _clamp(name, value)

    def consume(self, name, timeout=None):
        """Atomically read and clear a latch field; returns True if it was set. Timeout as in read()."""
        idx, kind, *_ = SCHEMA[name]
        if kind != LATCH:
            raise ValueError(f"{name} is not a latch field")
        with self._locked(timeout):
            was_set = self.array[idx] > 0
            self.array[idx] = 0
        return was_set


assert [f.name for f in fields(ControllerState)] == list(SCHEMA)
