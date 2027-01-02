# How tests are designed

These rules apply to every new or changed test. They say which cases a requirement needs, so that this does not depend on who writes the test.

## From a requirement to test cases

1. **List the inputs** of the requirement: stick values, button events, command line arguments, time, and the state VIDX is in.
2. **Divide each input into equivalence classes**: ranges in which VIDX shall behave the same way. Include the invalid ones.
3. **Pick the values**: one from each class, and at every limit between two classes the last value of the one and the first value of the other.
4. **Add the cases** that the techniques below call for.
5. **Take the expected result from the spec.** If the spec does not say what happens in a class, report that instead of copying what the code does.

Example: the zoom axis, REQ-ZOM-02 to REQ-ZOM-05. A step is the deflection × 0.2 without its decimal places.

| Class | Axis values | Step per cycle | Values to test |
| --- | --- | --- | --- |
| Decrease | 0 to 112 | -23 to -1 | 0, 112 |
| Below the dead zone, step too small | 113 to 116 | 0 | 113, 116 |
| Dead zone | 117 to 137 | 0 | 117, 127, 137 |
| Above the dead zone, step too small | 138 to 141 | 0 | 138, 141 |
| Increase | 142 to 255 | 1 to 23 | 142, 255 |
| Outside the axis range | below 0, above 255 | as 0 or 255 | -1, 256 (tested once for all controls, REQ-STA-01) |

## Which technique fits

| Situation | Technique | In VIDX |
| --- | --- | --- |
| A value with ranges | Equivalence classes and boundary values | Dead zone, DMX address, position limits |
| A small range that is fast to test | All values instead of a selection | All 256 stick values in `test_step_for_every_axis_value` |
| Several conditions decide together | Decision table, one case per row that differs | The control loop begins only when pan **and** tilt are not 0 (REQ-SYS-04) |
| Behaviour depends on a mode | State transitions: every allowed change, and for each mode the inputs that shall have no effect | The modes of [004-waypoints.md](../specs/004-waypoints.md) |
| Time or order matters | Just before and just after the time limit, other order, twice, held | Light button, the 0.3 s of the safe stop |
| Something fails | One case per kind of failure, and at different moments | Controller lost, adapter missing |
| Many settings that do not depend on each other | Every pair of values instead of every combination | Not needed yet |

Test invalid values one at a time. With two in one test, the first can hide the second.

Real time in SIL tests needs a tolerance. Test exact limits of values in unit tests, and choose times in SIL tests far enough from the limit that a slow computer does not change the result.

## How a test is written

- One behaviour per test. Use `pytest.mark.parametrize` for the classes, and give each case an `id` that names its class, such as `"first value that moves"`. The id appears in the test report and on the dashboard.
- Mark a test with each requirement it verifies, also if it covers only a part of it. All tests with the mark together have to cover the whole requirement.
- Use the lowest level that can prove the requirement. SIL tests are for what needs the whole program.
- Compare the full result where possible. A check for "has changed" misses a wrong amount.
- See every new test fail once, before the code exists or with a fault put into the code for a moment.

## Before the review

- Every class has a case, or the pull request says why not.
- Both sides of every limit are tested.
- Invalid input and failures are covered.
- If a limit in the code were off by one, a test would fail.

A requirement counted as covered by `tools/trace.py` has a test. Whether the test has the right cases is checked by these rules and the review, not by the tool.
