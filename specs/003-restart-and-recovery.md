# 003: Restart and recovery

Status: approved with pull request 18 and implemented, except REQ-SRV-01 and REQ-SRV-02. They follow once LOP-37 is settled (LOP-30).

## Goal

Before this spec, a single failed USB transfer ended the DMX output for good, while the service still looked healthy. The lamp was left with the last frame, possibly with the light on (LOP-30 to LOP-34 and LOP-36 in the [list of open points](../docs/open-points.md)). With this spec, VIDX survives short failures of the DMX adapter. After longer ones it ends with an error, and systemd starts it again.

A stick that is still deflected must not move the lamp when that happens. Sebastian decided on 2027-01-02: after an automatic restart, the lamp may follow the stick again only after it has been centred. One movement remains: at every start, the startup frame sends the lamp to its start position (see [What this means in practice](#what-this-means-in-practice)).

## Terms

- **Centred**: the values of pan and tilt are both known and both in the dead zone (REQ-MOV-01) at the same time. An axis value that VIDX has never received is not centred. Only the values after a complete controller report (`SYN_REPORT`) count, not those between two events of the same report. A short moment is enough, also between two cycles and also when the stick only passes through the centre.
- **Hold**: the named values (pan and tilt, or zoom) stay as they are, whatever the controller sends. The hold of pan and tilt and the hold of zoom begin and end independently of each other.
- **Interruption**: the time from the last successful DMX transmission before a failed or hanging one to the next successful one. Without an earlier success, it begins when VIDX first tries to open the adapter. If VIDX waited as in REQ-SYS-04 before the failed transmission, it begins with the attempt at that transmission, because nothing was to be sent during the wait. Once the control loop has begun, every time of more than 2 s between two successful transmissions is an interruption too, whatever the cause, for example a DMX process that stands still elsewhere.

All times are measured with a clock that never jumps when the system time changes.

Precedence over the other specs:

- During controller loss, REQ-STP-01 to REQ-STP-03 and REQ-STP-08 in [002](002-safe-stop.md) take precedence over this spec: the lamp stays still and dark, and centring has no effect.
- During a hold of pan and tilt, this spec takes precedence over the movement requirements in [001](001-baseline.md), during a hold of zoom over the zoom requirements there, and during either over the second sentence of REQ-STP-07: a stick held still does not move the lamp.
- The startup frame (REQ-SYS-03) is sent successfully only once per start. When the adapter is opened again after that, REQ-OUT-01 applies instead.
- REQ-OUT-03 and REQ-OUT-04 take precedence over REQ-STP-04: without a working DMX output, VIDX ends also after controller loss.

## Movement after a start

| Id | Requirement | Level |
| --- | --- | --- |
| REQ-RST-01 | After every start, VIDX shall hold pan and tilt at their start positions (REQ-MOV-10) until the stick has been centred once. | SIL |
| REQ-RST-02 | After every start, VIDX shall hold zoom at its start value (REQ-ZOM-07) until the zoom axis value has been known and in the dead zone once. | SIL |
| REQ-RST-03 | During a hold after a start or an interruption, `light_toggle` shall keep switching the light as in REQ-LGT-02. | SIL |
| REQ-RST-04 | At start, VIDX shall take the current values of the pan, tilt and zoom axes from the controller, without waiting for the first event. A stick at rest therefore counts as centred without being touched. | SIL |

These apply to every start, because VIDX cannot tell a restart by systemd from a start by hand.

## DMX output failures

| Id | Requirement | Level |
| --- | --- | --- |
| REQ-OUT-01 | When a transmission or opening the adapter fails, VIDX shall open the adapter and send again at the latest 0.5 s after the failed attempt, until it succeeds or REQ-OUT-03 applies. Pan, tilt, zoom and light shall continue from the values they had. | SIL |
| REQ-OUT-02 | After an interruption of more than 2 s, REQ-RST-01 and REQ-RST-02 shall apply again, with the values that pan, tilt and zoom had before the interruption. Only the axis values from the end of the interruption onwards count, so a stick at rest at that moment is centred at once. | SIL |
| REQ-OUT-03 | When an interruption has lasted 5 s, VIDX shall end with an exit code other than 0 and 2, at the latest 7 s after the interruption began. This includes an adapter missing at start and a transmission that never returns. It also includes a DMX process that hangs elsewhere after the control loop has begun. | SIL |
| REQ-OUT-04 | When the DMX process ends for any other reason, including being killed, VIDX shall end with an exit code other than 0 and 2 within 2 s. This also applies after controller loss. | SIL |
| REQ-OUT-05 | When VIDX ends because of REQ-OUT-03 or REQ-OUT-04, none of its processes shall keep running. | SIL |
| REQ-OUT-06 | When the controller was lost at least 0.3 s before the end of an interruption, the first transmission after it shall already have the light off, and pan, tilt and zoom shall keep the values they had before the interruption. | SIL |

When a transmission fails, the pan, tilt, zoom and light values calculated for it count as the values before the interruption. The position is at most one cycle of movement away from the last one sent, and a light press taken in that cycle is not lost. REQ-OUT-06 still switches the light off.

If the DMX process stood still or a transfer was slow without failing, the frame that was already calculated may still be sent once. REQ-OUT-02 and REQ-OUT-06 then apply from the next transmission.

The USB library gives up a transfer after 1 s. The limit of 2 s in REQ-OUT-02 lets VIDX survive one such timeout without centring.

## Service

| Id | Requirement | Level |
| --- | --- | --- |
| REQ-SRV-01 | `vidx.service` shall tell systemd to start VIDX again 5 s after it ended with an error, without limiting the number of attempts. | Unit |
| REQ-SRV-02 | `vidx.service` shall tell systemd not to start VIDX again after exit code 2 (REQ-SYS-02), because invalid arguments stay invalid. | Unit |
| REQ-SRV-03 | VIDX shall print the messages below within 0.3 s of the event, also when the output goes to the systemd journal. | SIL |

| Event | The line contains |
| --- | --- |
| A transmission fails, and an interruption begins with it | `DMX output interrupted` |
| Such an interruption ends | `DMX output restored` |
| The control loop begins or an interruption ends, and the stick has to be centred before pan and tilt may move | `Waiting for the stick to be centred` |
| The stick was centred, and the hold of pan and tilt ends | `Movement enabled` |
| VIDX ends because of REQ-OUT-03 or REQ-OUT-04 | `Ending:` and the reason |

## What this means in practice

- **Adapter unplugged for a few seconds:** VIDX continues by itself. After more than 2 s, the stick has to be centred before the lamp moves again.
- **Adapter unplugged for longer:** VIDX keeps restarting about every 10 s until the adapter is back. Then the lamp is dark, and the light has to be switched on again.
- **VIDX crashes while the adapter still works:** the lamp keeps the last frame, possibly with the light on, until the restart switches it off. That takes up to about 7 s plus the start, or up to about 12 s plus the start if VIDX hangs instead of crashing. If VIDX was started by hand, without systemd, nothing switches the light off.
- **After every restart the lamp moves to its start position by itself**, with the light off. This is the startup frame (REQ-SYS-03), and centring does not prevent it. The lamp can cross almost half its range, and with an unreliable adapter this repeats at every restart. Sebastian accepted this for now on 2027-01-02. LOP-42 may replace it later.

## Failure cases

- **Controller lost during an interruption:** nothing reaches the lamp, so the 0.3 s of spec 002 cannot be met. REQ-OUT-06 applies instead.
- **Controller missing at a restart:** as today, VIDX sends the startup frame and waits (DEV-03, LOP-12).
- **Light button pressed during an interruption:** presses after the cycle that failed count as one press when the output is back (REQ-LGT-02).
- **Stick held at exactly 0 at start:** the control loop does not begin until the value changes (DEV-04, LOP-14). The lamp stands still, which agrees with REQ-RST-01. Zoom and light do not react until then either, which is an exception to REQ-RST-02 and REQ-RST-03 until LOP-14 is resolved.
- **Adapter lost while VIDX waits as in REQ-SYS-04:** noticed only with the next transmission.

## Not covered

- Reconnecting after a controller loss (LOP-06). VIDX keeps running then, so systemd does not restart it.
- An orderly shutdown, and a main process that is terminated alone (LOP-08, DEV-06).
- Finding the right controller (LOP-09, LOP-37). Automatic restarts open `/dev/input/event4` again without anyone watching, and centring hardly protects against a wrong device. LOP-37 therefore has to be resolved before `vidx.service` restarts VIDX (LOP-30).
- Lost controller events (LOP-35).
- A Raspberry Pi that freezes or loses power (LOP-39).
- The user that the service runs as (LOP-38).

## Verification

SIL and unit tests cover all requirements. Those for REQ-SRV-01 and REQ-SRV-02 are marked as expected failures until LOP-30. Before release, Sebastian does a test on the real hardware:

1. Hold the stick, unplug the adapter for 3 s and plug it in again. The lamp may move only after the stick was centred.
2. Unplug the adapter for 30 s with the light on. Note whether the lamp stays lit. After plugging it in, VIDX has to come back by itself (until LOP-30: after a restart by hand), and a held stick must not move the lamp.

## Open questions

None.
