"""Structured (de)serialization of the flat multiprocessing array shared
between the input process and the DMX process."""
import ctypes
import multiprocessing as mp
from dataclasses import dataclass, fields

AXIS = "axis"      # continuous value, overwritten by the writer
BUTTON = "button"  # 0/1 level, overwritten by the writer
LATCH = "latch"    # set to 1 by the writer, consumed (cleared) by the reader


@dataclass
class ControllerState:
    abs_y: int = 0
    abs_z: int = 0
    abs_ry: int = 0
    abs_rz: int = 0
    btn_south: int = 0
    btn_east: int = 0
    btn_north: int = 0
    btn_west: int = 0
    btn_tl: int = 0
    btn_tr: int = 0


# name -> (slot index, kind, min, max). Single source of truth for the layout.
SCHEMA = {
    "abs_y": (0, AXIS, 0, 255),
    "abs_z": (1, AXIS, 0, 255),
    "abs_ry": (2, AXIS, 0, 255),
    "abs_rz": (3, AXIS, 0, 255),
    "btn_south": (4, BUTTON, 0, 1),
    "btn_east": (5, BUTTON, 0, 1),
    "btn_north": (6, BUTTON, 0, 1),
    "btn_west": (7, BUTTON, 0, 1),
    "btn_tl": (8, LATCH, 0, 1),
    "btn_tr": (9, LATCH, 0, 1),
}

ARRAY_SIZE = max(i for i, *_ in SCHEMA.values()) + 1

# evdev event code -> field name
ABS_CODES = {1: "abs_y", 0: "abs_z", 4: "abs_ry", 5: "abs_rz"}
KEY_CODES = {
    304: "btn_south",
    305: "btn_east",
    307: "btn_north",
    308: "btn_west",
    310: "btn_tl",
    311: "btn_tr",
}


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

    def read(self):
        with self.array.get_lock():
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

    def consume(self, name):
        """Atomically read and clear a latch field; returns True if it was set."""
        idx, kind, *_ = SCHEMA[name]
        if kind != LATCH:
            raise ValueError(f"{name} is not a latch field")
        with self.array.get_lock():
            was_set = self.array[idx] > 0
            self.array[idx] = 0
        return was_set


assert [f.name for f in fields(ControllerState)] == list(SCHEMA)
