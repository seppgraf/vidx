# 004: Waypoints controlled with the stick

Status: Planned, not implemented. Merging the pull request approves it, including the proposals at the end.

## Goal

The operator records a route of pan and tilt positions with the controller, saves it, and then drives the lamp along it in both directions with the left stick. The route survives a restart. Work order: [issue 15](https://github.com/seppgraf/vidx/issues/15).

There is one route. Curves, timed playback and changing the order of single waypoints are not part of this spec.

## Terms

- **Waypoint**: a pan and a tilt position, each from 0 to 65535.
- **Route**: two or more waypoints in order, joined by straight lines. The first is the **start**, the last is the **end**.
- **Saved route**: the route VIDX uses for movement. **Draft**: the waypoints recorded since programming was entered.
- **Step**: one unit of a 16-bit position. The length of a line is `√(Δpan² + Δtilt²)` in steps.
- **Centred**: the values of pan and tilt are both known, and both are in the dead zone of REQ-MOV-01 at the same moment. Only the values after a complete controller report (`SYN_REPORT`) count, not those between two events of the same report. Where a requirement says that the stick has been centred once, a short moment is enough, also between two cycles. 003 uses the same definition.
- **Held for** a time: the button is pressed for this time without a break. VIDX acts when the time is reached, not when the button is released.
- **Hold** (of the lamp): pan and tilt keep the last commanded position.
- **Deflection**, **cycle** and **position**: as in [001-baseline.md](001-baseline.md).

All times are measured with a clock that never jumps when the system time changes. All positions are commands. VIDX does not know where the lamp really is.

## Modes and buttons

This table is an overview. The requirements below it are binding.

| Mode | Left stick | South | North, held 0.5 s | West, held 0.5 s | East | South and right shoulder, both held 1 s |
| --- | --- | --- | --- | --- | --- | --- |
| Manual | Moves the lamp | | Select start, if centred | Select end, if centred | | Enter Programming |
| Selected | | Exit | Select start | Select end | Confirm, if centred | |
| Approach | Deflection cancels | Exit | Select start | Select end | Cancel | |
| Playback | Speed along the route | Exit | Select start | Select end | | |
| Ready | | Exit | Select start | Select end | | |
| Programming | Moves the lamp | | Short press: clear, twice | Short press: save | Record | Discard the draft |

**Waypoint mode** means Selected, Approach, Playback and Ready. VIDX is in Ready after an approach was canceled. South leaves waypoint mode at once, so South and right shoulder held together lead from there through Manual to Programming. Empty cells mean no effect. Left shoulder (light) and right stick (zoom) work the same in every mode.

| Id | Requirement | Level |
| --- | --- | --- |
| REQ-WPT-01 | VIDX shall use key codes 304 as South, 305 as East, 307 as North, 308 as West and 311 as right shoulder. | Unit |
| REQ-WPT-02 | VIDX shall act on every press of South and East, and in Programming of North and West, once and in the order of the presses, including presses shorter than a cycle and several presses in one cycle. REQ-WPT-04, REQ-WPT-35 and REQ-WPP-11 are the exceptions. | SIL |
| REQ-WPT-03 | Repeat events of a held button shall have no effect. | Unit |
| REQ-WPT-04 | VIDX shall ignore presses of these five buttons made before the control loop begins, also when the button is still held afterwards. | SIL |
| REQ-WPT-05 | After every start, VIDX shall be in Manual. A saved route shall not cause any movement by itself. | SIL |
| REQ-WPT-06 | In Manual and in waypoint mode, North held for 0.5 s shall select the start of the saved route, and West held for 0.5 s the end. VIDX enters Selected, and the lamp shall hold. A shorter press shall have no effect. | SIL |
| REQ-WPT-16 | From Manual, REQ-WPT-06 shall apply only if the stick is centred at the moment the 0.5 s are reached. Otherwise VIDX shall reject the selection and stay in Manual, and the button has to be pressed again. Within waypoint mode, a selection does not need a centred stick. | SIL |
| REQ-WPT-07 | In waypoint mode, South shall enter Manual, and the lamp shall hold. In Manual, South alone shall have no effect. | SIL |
| REQ-WPT-08 | In Manual, South and right shoulder both held at the same time for 1 s shall enter Programming with an empty draft, and the lamp shall hold. Nothing else shall enter Programming. The time counts from the later of the two presses, and not before VIDX is in Manual. | SIL |
| REQ-WPT-09 | A press of North, West or right shoulder shall cause at most one action, however long the button is held and whatever mode VIDX enters meanwhile. | Unit |
| REQ-WPT-10 | After every start, and after a change to Manual or Programming, the left stick shall have no effect until it has been centred once. Manual movement then continues from the held position. | SIL |
| REQ-WPT-11 | In Programming, the left stick shall move the lamp as specified by REQ-MOV-01 to REQ-MOV-09. | SIL |
| REQ-WPT-12 | Zoom and light shall follow REQ-ZOM-01 to REQ-ZOM-06 and REQ-LGT-02 in every mode, also while the lamp moves in Approach and Playback. REQ-RST-02 and REQ-OUT-02 in 003 apply: after a start and after an interruption, zoom works once its axis has been centred. | SIL |
| REQ-WPT-13 | A button without a function in the current mode shall have no effect. | Unit |
| REQ-WPT-14 | After the startup frame, VIDX shall begin the control loop as soon as the values of pan and tilt are both known, also when a value is 0. With REQ-RST-04 in 003, they are known at start without an event. This replaces REQ-SYS-04. | SIL |
| REQ-WPT-15 | In Ready and Selected, the lamp shall hold, whatever the left stick does. | SIL |
| REQ-WPT-37 | Whenever this spec says that the lamp shall hold or stop, in any mode, the commanded pan and tilt position shall be constant from 0.3 s after the cause at the latest, until this spec allows movement again. The cause is the button press, the reported axis value, the third report of lost events as in REQ-WPT-18, or the moment at which a button has been held for the required time. | SIL |
| REQ-WPT-17 | When Linux reports lost controller events (`SYN_DROPPED`), VIDX shall read the current values of all axes and buttons at once and continue with them. The loss itself shall not stop the lamp, switch the light, change the mode or require the stick to be centred. A button that is newly held then counts as pressed at that moment, and the time for which a button has been held starts again. | SIL |
| REQ-WPT-18 | When Linux reports lost controller events for the third time within 1 s, pan, tilt and zoom shall hold, the light shall go off, and Approach shall change to Ready. This takes precedence over REQ-WPT-12. It ends when no further loss has been reported for 1 s. From then on, pan and tilt shall hold until the stick has been centred once, and zoom until its axis has been centred once. The light shall stay off until `light_toggle` is pressed. Presses of any button made before this end shall have no effect, also when the button is still held afterwards. | SIL |

## Programming

| Id | Requirement | Level |
| --- | --- | --- |
| REQ-WPP-01 | In Programming, East shall add the currently commanded pan and tilt position to the end of the draft. | SIL |
| REQ-WPP-02 | VIDX shall reject a waypoint equal to the previous one in the draft, and keep the draft unchanged. | Unit |
| REQ-WPP-03 | In Programming, a second press of North within 5 s of the first shall empty the draft. VIDX stays in Programming, and the saved route does not change. | Unit |
| REQ-WPP-04 | The first press of North shall only request confirmation. The request shall expire after 5 s, and when East, South, West or right shoulder is pressed. | Unit |
| REQ-WPP-05 | In Programming, West shall save a draft with at least two waypoints, as it is at the moment of the press. After a successful save, exactly these waypoints become the saved route, and VIDX enters Manual. | SIL |
| REQ-WPP-11 | From this press until the save has succeeded or failed, the lamp shall hold, and VIDX shall ignore the five buttons of REQ-WPT-01, including every press that began before the save ended and is still held afterwards. After a failed save, the left stick shall have no effect until it has been centred once. | SIL |
| REQ-WPP-06 | VIDX shall reject saving a draft with fewer than two waypoints, and stay in Programming with the draft unchanged. | Unit |
| REQ-WPP-07 | When saving fails, VIDX shall stay in Programming with the draft unchanged. The saved route and its file shall keep their previous content. | SIL |
| REQ-WPP-08 | In Programming, South and right shoulder both held at the same time for 1 s shall discard the draft and enter Manual. The lamp shall hold, and the saved route does not change. | SIL |
| REQ-WPP-09 | In Programming, South alone shall have no effect except a message that the draft has to be saved or discarded first. | Unit |
| REQ-WPP-10 | While VIDX saves, the time between two DMX transmissions shall stay below 0.3 s, even if the storage takes 2 s. | SIL |
| REQ-WPP-12 | When a save has neither succeeded nor failed after 10 s, VIDX shall print a message that the storage does not respond. REQ-WPP-11 continues to apply. | SIL |

## Approach and playback

| Id | Requirement | Level |
| --- | --- | --- |
| REQ-WPT-21 | Without a saved route, VIDX shall reject the selection and stay in Manual. The left stick keeps moving the lamp. | Unit |
| REQ-WPT-22 | In Selected, East shall begin the approach only if the axis values reported last before the press are centred. Otherwise VIDX shall stay in Selected, and the lamp shall hold. | SIL |
| REQ-WPT-23 | In Approach, the lamp shall move in a straight line from the held position to the selected endpoint, at the approach speed. | SIL |
| REQ-WPT-24 | In Approach, East shall stop the movement and enter Ready. | SIL |
| REQ-WPT-25 | From the press of East that begins the approach, every reported pan or tilt axis value outside the dead zone shall stop the movement and enter Ready, also when the stick is back in the dead zone before the next cycle. | SIL |
| REQ-WPT-26 | In Approach, when the commanded position equals the selected endpoint, VIDX shall enter Playback at this end of the route. | SIL |
| REQ-WPT-27 | After entering Playback, the lamp shall hold for 1 s, whatever the left stick does, and after that until the stick has been centred once. A stick movement meant to cancel the approach therefore does not start playback. | SIL |
| REQ-WPT-28 | In Playback, a tilt axis value below `DEAD_ZONE_MIN` (stick up) shall move the lamp along the route towards the end, and a value above `DEAD_ZONE_MAX` (stick down) towards the start. | SIL |
| REQ-WPT-29 | In Playback, the speed shall be the playback speed times the deflection of the tilt axis, divided by the largest possible deflection in that direction (117 up, 118 down). | Unit |
| REQ-WPT-30 | In Playback, the lamp shall hold while the tilt axis value is in the dead zone. | SIL |
| REQ-WPT-31 | In Playback, the pan axis value shall have no effect after the stick has been centred as in REQ-WPT-27 or REQ-WPT-34. | SIL |
| REQ-WPT-32 | Every position commanded in Approach or Playback shall differ from a point on the planned line or route by less than 1 step in pan and in tilt. | Unit |
| REQ-WPT-33 | In Playback, the lamp shall stop at the start and at the end, and leave them again when the stick points the other way. | SIL |
| REQ-WPT-34 | In Approach and Playback, when more than 0.3 s have passed since the last successful DMX transmission, the lamp shall hold. Approach shall change to Ready. Playback shall hold until the stick has been centred once. | Unit |
| REQ-WPT-35 | Presses of the five buttons made between two successful DMX transmissions that are more than 0.3 s apart shall be ignored in every mode. | Unit |
| REQ-WPT-36 | In Approach and Playback, the distance covered shall be the speed times the time since the previous cycle. Time before the movement was allowed, and time between two successful DMX transmissions more than 0.3 s apart, shall not count, so the lamp never catches up after a pause. Steps smaller than 1 shall add up. | Unit |

## Settings

| Id | Requirement | Level |
| --- | --- | --- |
| REQ-WPT-40 | VIDX shall accept `--approach-speed` in steps per second, default 1700. | Unit |
| REQ-WPT-41 | VIDX shall accept `--playback-speed` in steps per second, default 3400. It is the speed at full deflection. | Unit |
| REQ-WPT-42 | A speed that is not a number above 0 and up to 6900 shall end the program with exit code 2 before any hardware is opened. | SIL |
| REQ-WPT-43 | VIDX shall accept `--route-file` with the path of the route file. Without it, the path shall be `vidx/route.json` in `$XDG_STATE_HOME`, or in `~/.local/state` if that variable is not set or not an absolute path. | Unit |

For comparison: in Manual, full deflection moves one axis by at most about 6900 steps per second. The full range of an axis therefore takes about 9.4 s in Manual, 19 s at the default playback speed and 39 s at the default approach speed.

## Route file

| Id | Requirement | Level |
| --- | --- | --- |
| REQ-WPF-01 | The route file shall be a JSON object with `version` (the number 1), `fixture` (the name of the fixture profile) and `waypoints` (a list of `[pan, tilt]` in route order). | Unit |
| REQ-WPF-02 | VIDX shall read the route file once at start. | SIL |
| REQ-WPF-03 | A route file shall be valid only if it can be read, matches REQ-WPF-01, names the fixture profile in use, and has at least two waypoints, only whole numbers from 0 to 65535, and no two equal waypoints in a row. | Unit |
| REQ-WPF-04 | When the route file is not valid, VIDX shall start without a saved route, report the reason, and leave the file unchanged. Manual control shall work as usual. | SIL |
| REQ-WPF-05 | When the route file does not exist, VIDX shall start without a saved route. This is not an error. | SIL |
| REQ-WPF-06 | VIDX shall check a draft against the rules of REQ-WPF-03 before it writes the file. | Unit |
| REQ-WPF-07 | When VIDX is killed at any moment while saving, the route file shall hold either the complete previous content or the complete new content. | Unit |
| REQ-WPF-08 | VIDX shall flush the new content to the storage device before it replaces the previous file. | Unit |
| REQ-WPF-09 | When the folder of the route file does not exist, VIDX shall create it when saving. | Unit |

## Operating manual

| Id | Requirement | Level |
| --- | --- | --- |
| REQ-WPT-60 | The repository shall contain a manual, linked from the README, that explains step by step how to program waypoints and how to drive along them. For each step it shall give the buttons to press in order, how long to hold them, and the message VIDX prints. Before the first step, it shall say to use a controller on a USB cable until LOP-07 is measured, and to keep a way to cut the power of the lamp within reach. | Unit |
| REQ-WPT-61 | The manual shall contain at least these examples with their complete button sequence: record and save a route of three waypoints, clear a draft and record it again, discard a draft, and drive to the start and along the route in both directions. | Unit |
| REQ-WPT-62 | Each button sequence in these examples shall lead to the result that the manual describes. | SIL |

The manual is written together with the implementation. This example shows the sequences as specified here:

| Step | Do this | Result |
| --- | --- | --- |
| 1 | Hold South and right shoulder together for 1 s, then let go | Programming, empty draft |
| 2 | Let the stick return to the centre, move the lamp to the first position, press East | 1 waypoint |
| 3 | Move the lamp to the second position, press East | 2 waypoints |
| 4 | Move the lamp to the third position, press East | 3 waypoints |
| 5 | Press West | Route saved, Manual |
| 6 | Leave the stick in the centre, hold North for 0.5 s | Start selected, the lamp stands still |
| 7 | Leave the stick in the centre, press East | The lamp moves slowly to the start |
| 8 | Wait 1 s after it has arrived, then push the stick up | The lamp moves along the route towards the end |
| 9 | Press South | Manual. The stick moves the lamp again once it has been centred |

## Messages

| Id | Requirement | Level |
| --- | --- | --- |
| REQ-WPT-50 | VIDX shall write one line to standard output for each of these events: a change of mode, a recorded waypoint with the new number of waypoints, a request to clear, a cleared draft, a selected endpoint, a saved or loaded route with its number of waypoints, lost controller events (at most one line per second), the beginning and the end of a stop as in REQ-WPT-18, and every rejected action or error with its reason. | SIL |
| REQ-WPT-51 | Each line shall be written within 0.3 s of the event, also when the output goes to a file or to the systemd journal. | SIL |

## Failure cases

- **Controller lost:** the safe stop in [002-safe-stop.md](002-safe-stop.md) applies in every mode and takes precedence over this spec. The lamp holds within 0.3 s, and the light goes off. An unsaved draft is lost with the restart that follows.
- **Wireless controller goes silent:** until Linux reports the loss, VIDX cannot tell a silent controller from one at rest (REQ-STP-07, LOP-07). In Approach, the lamp then moves on to the endpoint although the stick is at rest, and no button can stop it. At the default speed this takes up to 55 s. In Playback, it moves on to the end of the route if the stick was deflected. Sebastian accepted this on 2027-01-02, on the condition that waypoints are used only with a USB cable until LOP-07 is measured.
- **Restart:** REQ-WPT-05 applies, so the lamp follows the route again only after an endpoint was selected and confirmed. In Manual, the stick moves the lamp only after it has been centred once, as Sebastian decided for LOP-34. REQ-WPT-10 includes this. REQ-RST-01 in the spec for restart and recovery (003, written in parallel) defines it for VIDX without waypoints.
- **DMX adapter lost:** VIDX can no longer reach the lamp (DEV-02, LOP-32). This spec does not change that.
- **Storage hangs while VIDX has to end:** Linux cannot end a process that waits for a storage device which does not respond. If the DMX output fails during such a save, VIDX still ends in time (REQ-OUT-03, REQ-OUT-04), but the process that saves can remain until the storage responds. This is the only exception to REQ-OUT-05. That process has no access to the controller or the adapter. systemd can wait several minutes for it before it starts VIDX again, and until then the lamp keeps the last frame, possibly with the light on.
- **Control loop delayed or DMX output interrupted:** REQ-WPT-34 and REQ-WPT-35. An approach does not continue by itself afterwards. After a longer DMX interruption, REQ-OUT-02 in 003 applies as well. A loop that hangs completely cannot stop the lamp itself (LOP-33).
- **Lost controller events:** a few lost events in normal operation are not visible at the lamp, because VIDX continues with the current values (REQ-WPT-17). What happened in between is unknown: a short press, or a short deflection that should cancel an approach, can be missing and has to be repeated. A stick that is still deflected cancels the approach as usual (REQ-WPT-25). If the losses repeat, the controller can no longer be trusted, and the lamp stops and goes dark (REQ-WPT-18). If the current values cannot be read, the input process ends, which counts as a controller loss (002).

## Changes to existing specs

- REQ-WPT-14 replaces REQ-SYS-04 and settles DEV-04 and the first part of LOP-14. The implementation removes REQ-SYS-04 from 001 and updates DEV-12 as well as the failure cases of 002 and the text of 003, which refer to it.
- In waypoint mode, this spec takes precedence over REQ-MOV-01 and REQ-MOV-04 to REQ-MOV-08. In Manual and Programming, 001 applies, except while this spec or 003 requires the lamp to hold.
- REQ-OUT-05 in 003 gets one exception: the process that saves can remain while the storage does not respond (see Failure cases). The implementation adds a reference to it in 003.
- REQ-STP-07 in 002 says that a stick held still keeps moving the lamp. This does not apply while this spec requires the lamp to hold. The rest of 002 is not affected.
- `action_1` to `action_4` and `effect_toggle` get a function, which settles a part of DEV-10 and LOP-17.
- The shared state keeps only the current level of the action buttons. REQ-WPT-02 needs a different way to pass presses between the processes, and REQ-WPT-25 one to pass short deflections, so the architecture step has to come before the code.
- Right shoulder is `effect_toggle`, which today stays pending until it is consumed and does not report its release. Holding it for 1 s needs the release, so REQ-STA-03 and its test will no longer apply to `effect_toggle`.

## Limits

- The lamp follows with a delay and has its own top speed, so its real path can cut corners.
- VIDX knows no obstacles and no shortest way around the pan axis, and it cannot guarantee that the lamp stops at once.
- The mode is visible only in the messages, not on the controller or the lamp (LOP-50).
- Waypoints may be used only with a controller on a USB cable until LOP-07 is measured.
- VIDX has no emergency stop (LOP-10). Keep a way to cut the power of the lamp within reach.

## Verification

Unit and SIL tests cover the requirements. Before release, Sebastian does a supervised lamp test with unobstructed travel: record and save three waypoints, restart, approach both ends, play in both directions, cancel an approach with East and with the stick, and disconnect the controller once during an approach and once during playback. With a wireless controller, also switch it off or carry it out of range during an approach, and measure how long the lamp keeps moving (LOP-07). The test also shows whether stick up moves towards the end, and whether the buttons match their names on the real controller (LOP-21).

The README gets a link to the manual, the controls, the route file, the speeds, the permissions the service needs for the route file, the restriction to a USB cable, and the steps of the lamp test.

## Proposals to confirm

Sebastian confirms these by merging, or changes them in the pull request. The first five answer the questions in issue 15.

| | Question | Proposal | Where |
| --- | --- | --- | --- |
| 1 | What happens to an unsaved draft when South is pressed? | Nothing. South alone has no effect until the draft is saved or discarded. | REQ-WPP-09 |
| 2 | How is a draft discarded? | With the same buttons as entering: South and right shoulder held for 1 s. This replaces a separate confirmation. | REQ-WPP-08 |
| 3 | What happens if the stick is moved during the approach? | The approach is canceled, so any stick movement stops the lamp. | REQ-WPT-25 |
| 4 | In which unit are the speeds given? | Steps per second along the route, because VIDX does not know the angles of the lamp. Equal numbers can therefore look different in pan and tilt. | REQ-WPT-40 to REQ-WPT-42 |
| 5 | What if the file is damaged or belongs to another fixture? | VIDX starts without a route and leaves the file alone. The next save replaces it. | REQ-WPF-04 |
| 6 | Which mode follows after saving or discarding a draft? | Manual, because South only ends waypoint mode, and North and West enter it again directly. | REQ-WPP-05, REQ-WPP-08 |
| 7 | Does programming start with the saved route or empty? | Empty. Adding to a saved route is not possible. | REQ-WPT-08 |
| 8 | Is the light also switched off when the controller is lost on a route? | Yes, as decided for the safe stop. | 002 |
| 9 | Which default speeds and limits? | 1700 and 3400 steps per second, at most 6900. To be checked in the lamp test. | REQ-WPT-40 to REQ-WPT-42 |
| 10 | What does the lamp do when Linux has lost controller events? (Added with [ADR 0005](../docs/adr/0005-controller-reports-and-pure-control.md), changed after Sebastian's comment of 2027-01-02) | Nothing visible after the first two losses. At the third within 1 s, it stops and the light goes off. | REQ-WPT-17, REQ-WPT-18 |
| 11 | What if the storage hangs at the moment VIDX has to end? (Added with ADR 0005) | VIDX ends without waiting for the process that saves. The restart can then take several minutes. | Failure cases |

## Decisions

From Sebastian's review on 2027-01-02:

- North and West, held for more than 0.5 s, enter waypoint mode and select the start or the end. This works only while pan and tilt are in the dead zone.
- South only ends waypoint mode.
- Programming is entered only with right shoulder held for 1 s while South is pressed.
- Zoom works in every mode, for example during an approach, once it has been centred after a start. The safe stop is the exception.
- There is a step-by-step manual with button sequences and examples.

These replace the button mapping in issue 15.

## Open questions

None besides the proposals above.
