# 002: Safe stop when the controller is lost

Status: approved when its pull request is merged. Not implemented yet.

## Goal

When the controller disconnects, nobody can stop the lamp any more. Today it keeps moving to its limit with the light on (DEV-01 in [001-baseline.md](001-baseline.md)). With this spec it stands still and goes dark by itself.

The behaviour follows Sebastian's decision of 2027-01-01: pan, tilt and zoom hold their position, and the light goes off.

## Terms

**Controller loss**: the state defined by REQ-STP-05 to REQ-STP-07. It begins at the moment named there and lasts until VIDX is restarted.

During controller loss, this spec takes precedence over the movement, zoom and light requirements in 001.

## When the controller counts as lost

| Id | Requirement | Level |
| --- | --- | --- |
| REQ-STP-05 | When reading the controller device fails because Linux reports the device as gone, VIDX shall treat this as controller loss. | SIL |
| REQ-STP-06 | When the input process ends for any other reason, including being killed, VIDX shall treat this as controller loss. | SIL |
| REQ-STP-07 | While the controller is connected but sends no events, VIDX shall not treat this as controller loss. A stick held still keeps moving the lamp. | SIL |

## What VIDX does then

| Id | Requirement | Level |
| --- | --- | --- |
| REQ-STP-01 | From 0.3 s after controller loss at the latest, VIDX shall keep the pan, tilt and zoom values constant at the position reached by then. | SIL |
| REQ-STP-02 | From 0.3 s after controller loss at the latest, the light shall be off. | SIL |
| REQ-STP-03 | After controller loss the light shall stay off, even if `light_toggle` was pressed just before the loss. | SIL |
| REQ-STP-04 | After controller loss VIDX shall keep sending DMX transmissions as in REQ-DMX-01 and REQ-DMX-07. | SIL |

Sebastian accepted the limit of 0.3 s on 2027-01-01. It leaves room for about three cycles. At full deflection the lamp moves about 3 % of its pan range in that time.

REQ-STP-04 keeps the hold position and the dark light under the control of VIDX. What the lamp does without a DMX signal depends on the lamp.

## Failure cases

- **Controller lost before the control loop starts:** only the startup frame has been sent, so the lamp stands still and the light is off. This stays as it is (DEV-03, DEV-12).
- **DMX adapter lost:** VIDX can no longer reach the lamp, so this spec cannot help (DEV-02).
- **Main process terminated:** not covered (DEV-06).

## Not covered

- **Reconnecting.** As today, VIDX has to be restarted before the controller works again. Automatic reconnection needs its own spec, because it must define when the lamp may move again.
- **A wireless controller that goes silent.** VIDX reacts once Linux reports the loss. Until then a silent controller looks the same as a stick held still (REQ-STP-07).

## Verification

SIL tests cover all seven requirements. Those that VIDX does not meet yet are marked as expected failures until the change is implemented. Before release, Sebastian does a lamp test: move the lamp with the light on, disconnect the controller, and check that it stops and goes dark.

## Open questions

None.
