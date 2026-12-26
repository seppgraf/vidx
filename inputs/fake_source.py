from .base import InputSource


class FakeSource(InputSource):
    """Replays scripted (control, value) events; for tests and development."""

    name = "fake"

    def __init__(self, events=()):
        self.events = list(events)

    def run(self, state):
        for control, value in self.events:
            state.set(control, value)
