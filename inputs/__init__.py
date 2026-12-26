from .base import InputSource
from .evdev_source import EvdevSource
from .fake_source import FakeSource

SOURCES = {"evdev": EvdevSource, "fake": FakeSource}


def create_source(name="evdev", **options):
    try:
        return SOURCES[name](**options)
    except KeyError:
        raise ValueError(f"unknown input source {name!r}; available: {sorted(SOURCES)}")
