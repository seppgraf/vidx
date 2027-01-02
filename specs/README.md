# Specifications

These files say what VIDX does. Code, tests and reviews refer to them.

## Rules

- One row is one requirement: an observable behaviour with values, limits and units.
- Ids have the form `REQ-<AREA>-<two digits>`. An id is never reused, even after its requirement is removed.
- "Shall" is binding. How the code achieves it belongs in `docs/DESIGN.md`.
- Every requirement names the lowest test level that can prove it: Unit, SIL, HIL or Lamp.
- New specs list the classes of each input and what happens in them. [testing.md](../docs/testing.md) describes how tests are derived from that.
- Known weaknesses get a `DEV-<two digits>` id. They describe what happens today, not what is wanted.
- Merging a pull request with a spec approves the spec. Every spec on `main` is therefore approved.
- A spec that is merged without tests before its implementation has a status line that starts with `Status: Planned`. Its requirements need no test yet. The pull request that implements it changes the status, and CI fails as soon as one of these requirements has a test while the status is still planned.

`uv run python tools/trace.py` shows which requirement has a test. All tests marked with a requirement together have to cover all of it.

| File | Content | Status |
| --- | --- | --- |
| [001-baseline.md](001-baseline.md) | Behaviour of the code at commit `479ea75` | Approved with pull request 7 |
| [002-safe-stop.md](002-safe-stop.md) | Lamp stands still and goes dark when the controller is lost | Approved with pull request 9 |
| [003-restart-and-recovery.md](003-restart-and-recovery.md) | VIDX recovers from DMX failures, and the lamp moves only after the stick was centred | Not implemented yet |
| [004-waypoints.md](004-waypoints.md) | Record a route and drive the lamp along it with the stick | Planned |

New specs start from [template.md](template.md).
