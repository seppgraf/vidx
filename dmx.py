"""Translate semantic moving-head controls into a DMX universe."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


UNIVERSE_SIZE = 512
DEFAULT_FIXTURE = "uking-zq02356"


@dataclass(frozen=True)
class MovingHeadState:
    pan: int = 0x7F00
    tilt: int = 0x7F00
    zoom: int = 0
    light_on: bool = False


class FixtureProfile(Protocol):
    channel_count: int
    startup_state: MovingHeadState

    def encode(self, state: MovingHeadState) -> bytes:
        """Return values in fixture channel order, starting at relative channel 1."""
        ...


class UKingZQ02356:
    channel_count = 13
    startup_state = MovingHeadState(pan=0x7F7F, tilt=0x7F7F)

    def encode(self, state: MovingHeadState) -> bytes:
        level = 255 if state.light_on else 0
        return bytes((
            *state.pan.to_bytes(2, "big"),
            *state.tilt.to_bytes(2, "big"),
            126,         # Pan/tilt speed
            state.zoom,
            0,           # Effect disabled
            level,       # Dimmer
            0,           # Unused
            0, 0, 0,     # Red, green, blue
            level,       # White
        ))


FIXTURE_PROFILES: dict[str, FixtureProfile] = {DEFAULT_FIXTURE: UKingZQ02356()}


@dataclass(frozen=True)
class Fixture:
    profile: FixtureProfile
    address: int = 1

    def __post_init__(self) -> None:
        if self.profile.channel_count < 1:
            raise ValueError("Fixture profile must use at least one DMX channel")
        last_address = UNIVERSE_SIZE - self.profile.channel_count + 1
        if not 1 <= self.address <= last_address:
            raise ValueError(
                f"DMX address {self.address} is outside the valid range "
                f"1-{last_address} for this {self.profile.channel_count}-channel fixture"
            )

    def serialize(self, state: MovingHeadState) -> list[int]:
        values = self.profile.encode(state)
        if len(values) != self.profile.channel_count:
            raise ValueError("Fixture profile output does not match its declared channel count")
        frame = [0] * UNIVERSE_SIZE
        start = self.address - 1
        frame[start:start + len(values)] = values
        return frame

    def startup_frame(self) -> list[int]:
        return self.serialize(self.profile.startup_state)
