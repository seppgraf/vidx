# 0001: Baseline before change

Date: 2026-12-27. Status: Accepted

## Context

VIDX controls real hardware and has no specification. Agents will write much of the future code. Without a reference, nobody can tell an intended change from an accident.

## Options

1. Fix known weaknesses first, then document and test.
2. Describe and test today's behaviour first, then change it.

## Decision

Option 2, as Sebastian decided on 2026-12-27: factory, then specification, architecture and design, then unit and SIL tests, and only then changes and refactoring.

## Consequences

- Product code stays unchanged until the baseline tests are complete.
- Known weaknesses remain for now, including DEV-01, where the lamp keeps moving after the controller disconnects. Operators need a way to switch the lamp off independently.
- Weaknesses are recorded in `specs/001-baseline.md` and tested as expected failures.
