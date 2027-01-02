from abc import ABC, abstractmethod


class InputSource(ABC):
    """Translates one kind of input hardware into semantic controls."""

    name = "input"

    @abstractmethod
    def run(self, state):
        """Blocking loop; translate device events into state.update([(control, value), ...])."""
