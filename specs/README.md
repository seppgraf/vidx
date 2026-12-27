# Specifications

These files say what VIDX does. Code, tests and reviews refer to them.

## Rules

- One row is one requirement: an observable behaviour with values, limits and units.
- Ids have the form `REQ-<AREA>-<two digits>`. An id is never reused, even after its requirement is removed.
- "Shall" is binding. How the code achieves it belongs in `docs/DESIGN.md`.
- Every requirement names the lowest test level that can prove it: Unit, SIL, HIL or Lamp.
- Known weaknesses get a `DEV-<two digits>` id. They describe what happens today, not what is wanted.
- A spec is `Draft` until Sebastian approves it in the pull request. Then it becomes `Approved`.

`uv run python tools/trace.py` shows which requirement has a test. Mark a test with a requirement only if the test covers all of it.

| File | Content | Status |
| --- | --- | --- |
| [001-baseline.md](001-baseline.md) | Behaviour of the code at commit `479ea75` | Draft |

New specs start from [template.md](template.md).
