# 002: Safe stop when the controller is lost

Status: approved with pull request 9 and implemented. REQ-STP-09 was added with the implementation.

## Goal

When the controller disconnects, nobody can stop the lamp any more. At the baseline it kept moving to its limit with the light on (DEV-01 in [001-baseline.md](001-baseline.md)). With this spec it stands still and goes dark by itself.

The behaviour follows Sebastian's decision of 2027-01-01: pan, tilt and zoom hold their position, and the light goes off.

## Terms

**Controller loss**: the state defined by REQ-STP-05 to REQ-STP-07. It begins at the moment named there and lasts until VIDX is restarted.

During controller loss, this spec takes precedence over the movement, zoom and light requirements in 001.

## When the controller counts as lost

| Id | Requirement | Level |
| --- | --- | --- |
| REQ-STP-05 | When reading the controller device fails because Linux reports the device as gone, VIDX shall treat this as controller loss. | SIL |
| REQ-STP-06 | When the input process ends for any other reason, including being killed, VIDX shall treat this as controller loss. | SIL |
| REQ-STP-07 | While the controller is connected but sends no events, however long, VIDX shall not treat this as controller loss. A stick held still keeps moving the lamp. | SIL |

## What VIDX does then

| Id | Requirement | Level |
| --- | --- | --- |
| REQ-STP-01 | From 0.3 s after controller loss at the latest, VIDX shall keep the pan, tilt and zoom values constant at the position reached by then. | SIL |
| REQ-STP-02 | From 0.3 s after controller loss at the latest, the light shall be off. | SIL |
| REQ-STP-03 | A press of `light_toggle` that is still pending at controller loss shall not switch the light on later than 0.3 s after the loss. | SIL |
| REQ-STP-04 | Once the control loop has begun, VIDX shall keep sending DMX transmissions as in REQ-DMX-01 and REQ-DMX-07 after controller loss. | SIL |
| REQ-STP-08 | When the controller was lost at least 0.3 s before the control loop begins, pan, tilt and zoom shall stay at their start positions (REQ-MOV-10, REQ-ZOM-07) and the light shall stay off. | SIL |
| REQ-STP-09 | When the input process is killed while it writes a control value, the DMX loop shall not block, and REQ-STP-01 to REQ-STP-04 shall apply. | Unit |

Sebastian accepted the limit of 0.3 s on 2027-01-01. It leaves room for about three cycles. At full deflection the lamp moves about 3 % of its pan range in that time.

Within the 0.3 s, a press made just before the loss may still switch the light on briefly. Until VIDX notices the loss, it cannot tell such a press from any other.

All requirements apply from the first frame of the control loop. The small jump from the startup frame to the start position (DEV-05) remains.

REQ-STP-04 keeps the hold position and the dark light under the control of VIDX. What the lamp does without a DMX signal depends on the lamp.

## Failure cases

- **Controller lost before pan and tilt have both reported a value:** the control loop does not begin (REQ-SYS-04). Only the startup frame is sent, so the lamp stands still and the light is off. This stays as it is (DEV-03, DEV-12).
- **Controller lost after both have reported, but before the control loop begins:** this can happen while the DMX adapter is being opened. The loop then begins with the last stick values, so REQ-STP-08 applies.
- **Input process killed while it writes a control value:** REQ-STP-09 covers this. The SIL tests cannot hit this moment, so it has a unit test.
- **DMX adapter lost:** VIDX can no longer reach the lamp, so this spec cannot help. See [003-restart-and-recovery.md](003-restart-and-recovery.md).
- **Main process terminated:** not covered (DEV-06).

## Not covered

- **Reconnecting.** As today, VIDX has to be restarted before the controller works again. Automatic reconnection needs its own spec, because it must define when the lamp may move again.
- **A wireless controller that goes silent.** VIDX reacts once Linux reports the loss. Until then a silent controller looks the same as a stick held still (REQ-STP-07).

## Verification

SIL tests cover REQ-STP-01 to REQ-STP-08, and a unit test covers REQ-STP-09. Before release, Sebastian does a lamp test: move the lamp with the light on, disconnect the controller, and check that it stops and goes dark.

## Open questions

None.
