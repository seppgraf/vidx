# List of open points (LOP)

Everything that is known but not resolved yet. Sebastian can change any priority.

| Priority | Meaning |
| --- | --- |
| High | The lamp can move or stay lit without control |
| Medium | VIDX can fail without notice, or a decision or step holds up further work |
| Low | Comfort, accuracy or tidiness |

A point is resolved in a pull request that sets its status to `Done in #<number>`. New points get the next free id, and ids are never reused. `DEV` ids are explained in [001-baseline.md](../specs/001-baseline.md).

## Safe stop

These points belong to [002-safe-stop.md](../specs/002-safe-stop.md). LOP-02 to LOP-05 come from the review of pull request 9.

| Id | Point | Priority | Status |
| --- | --- | --- | --- |
| LOP-01 | Implement the safe stop (DEV-01). | High | Done in #12 |
| LOP-02 | An input process killed while it holds the lock of the shared state blocks the DMX loop. Needs its own requirement id and a unit test. | High | Done in #12 |
| LOP-03 | No test covers a controller loss before pan and tilt have both reported. | Medium | Done in #12 |
| LOP-04 | The tests watch only about 1.3 s after the loss, so a later reconnect would go unnoticed. Extend one test to several seconds and check that the controller is opened only once. | Medium | Done in #12 |
| LOP-05 | The test for REQ-STP-07 is silent for only 3 s. The review of the implementation has to check that there is no inactivity timeout. | Low | Done in #12 |
| LOP-29 | Lamp test of the safe stop by Sebastian on the real hardware. | High | Done in #19 |
| LOP-06 | Automatic reconnection after a controller loss needs its own spec. | Medium | Open |
| LOP-07 | It is not known how long Linux takes to report a wireless controller that is out of range or has an empty battery. Until then the lamp can keep moving, and the safe stop does not cover this time. Measure it on the real controller. Until then, the waypoints planned in [004-waypoints.md](../specs/004-waypoints.md) may be used only with a USB cable. | High | Open |

## Behaviour of VIDX

| Id | Point | Priority | Status |
| --- | --- | --- | --- |
| LOP-08 | If only the main process is terminated, the other two keep controlling the lamp. There is no orderly shutdown (DEV-06). Under systemd the other two are ended as well, but the last frame sent can have the light on. | High | Open |
| LOP-09 | The device and its value range are not checked. An unsuitable device can move the lamp at full speed (DEV-11). | High | Open |
| LOP-10 | There is no emergency stop: no button stops the lamp and switches the light off. Sebastian decides whether one is wanted. | Medium | Open |
| LOP-11 | When the DMX adapter is lost during operation, VIDX can no longer switch the light off and does not recover (DEV-02). Whether the lamp stays lit has not been tested. | High | Open |
| LOP-28 | A DMX adapter missing at start goes unnoticed (DEV-02). | Medium | Open |
| LOP-12 | A controller missing at start goes unnoticed (DEV-03). The SIL simulation cannot reproduce this yet. | Medium | Open |
| LOP-13 | The cycle has no upper time limit, and movement is per cycle instead of per second (DEV-07). A slow USB transfer could also exceed the 0.3 s of the safe stop. | Medium | Open |
| LOP-14 | The control loop does not begin while pan or tilt is 0, and until then the light button has no visible effect (DEV-04, DEV-12). | Low | Open |
| LOP-15 | The lamp makes a small jump after the startup frame (DEV-05). | Low | Open |
| LOP-16 | The dead zone is wider for zoom and not centred for pan and tilt (DEV-08, DEV-09). | Low | Open |
| LOP-17 | Six controls are recorded but have no effect (DEV-10). Use or remove them. | Low | Open |
| LOP-50 | The mode planned in [004-waypoints.md](../specs/004-waypoints.md) is visible only in the messages. At the lamp, nobody sees whether the stick moves it freely, along the route or not at all. Decide whether the controller should show it, for example with its light or vibration. | Low | Open |
| LOP-52 | The spec does not say what happens when a button event has the value 2, which Linux can send repeatedly for a held key. Today each of them switches the light again. It is not known whether the controller sends them. For the waypoint buttons, REQ-WPT-03 already rules this out. A negative value, which no real button should send, would clear a pending press, against REQ-STA-03. | Low | Open |

## Operation and recovery

These points come from the robustness review of 2027-01-01. "Observed" means seen in the whole program with simulated hardware, on `main` and on pull request 12. LOP-18 is the spec they belong to. Suggested order: LOP-31 to LOP-34, then LOP-37 and LOP-19, then LOP-30, then the rest by priority. LOP-34, LOP-37 and LOP-19 come before LOP-30, because automatic restarts open the controller again and can move the lamp without anyone watching.

| Id | Point | Priority | Status |
| --- | --- | --- | --- |
| LOP-30 | systemd does not restart VIDX after a failure, because `vidx.service` sets no `Restart=` and the default is `no`. Add `Restart=on-failure` with a `RestartSec=` of a few seconds: with the default of 0.1 s, a missing adapter would soon use up the allowed number of starts. Works only together with LOP-31. Specified in [003](../specs/003-restart-and-recovery.md). | Medium | Open |
| LOP-31 | The main process does not notice that the DMX process has ended, so the service looks healthy without output. When both child processes have failed, VIDX ends with exit code 0, which systemd takes for success (observed). As soon as the DMX process ends, VIDX has to end the input process and then itself with an error. Otherwise it waits for the input process and never ends. This is the common cause of LOP-11 and LOP-28. Specified in 003. | High | Open |
| LOP-32 | A single failed USB transfer ends the DMX output for good, and the lamp is left with the last frame, possibly with the light on (observed). pyusb gives up a transfer after 1 s. Retry and reopen the adapter for a limited time, then end with an error. Specified in 003. | High | Open |
| LOP-33 | A DMX loop that hangs is not detected (observed), and the lamp is left with the last frame, possibly with the light on. Specified in 003 without a systemd watchdog: VIDX itself ends after 5 s without a transmission (REQ-OUT-03). | High | Open |
| LOP-34 | After an automatic restart the lamp would swing to its start position and follow a stick that is still deflected. Sebastian decides when it may move again, for example only after the stick was centred once. Same question as in LOP-06, and to be settled before LOP-30. Decided on 2027-01-02: only after the stick was centred. Specified in 003, not implemented yet. | High | Open |
| LOP-35 | When Linux reports lost controller events (`SYN_DROPPED`), VIDX ignores it. If the release of a stick is lost, the lamp keeps moving until the next event of that axis. Read the current axis values again in this case. Found in the code, not observed. | High | Open |
| LOP-36 | Status messages do not reach the systemd journal while VIDX runs, and are lost when it is stopped, because Python buffers them (observed with output to a file). Specified in 003. | Medium | Open |
| LOP-37 | The number in `/dev/input/event4` can change after a reconnect or reboot. Linux also creates a motion sensor device for a PS4 controller, which uses the same axis codes as pan and tilt with a far larger range, so opening it would trigger LOP-09. Find the controller by its name and capabilities instead. | High | Open |
| LOP-38 | The service runs as root. Use an own user with access to only the controller and the adapter. | Low | Open |
| LOP-39 | It is not known what happens when the Raspberry Pi itself freezes or loses power: whether its hardware watchdog is on, and what the adapter and the lamp do without new data. Until then the light may stay on. Test it on the real hardware. | High | Open |

## Specification

| Id | Point | Priority | Status |
| --- | --- | --- | --- |
| LOP-18 | Operation on the Raspberry Pi (`vidx.service`, `start.sh`) is only partly specified: 003 covers the restart after a failure. | Medium | Open |
| LOP-19 | The lamp moves to its start position when VIDX starts. The spec gives the values but does not name this movement. With 003 it also happens after every automatic restart, with the light off and without anyone watching. Sebastian decides before LOP-30 whether this is acceptable. | High | Open |
| LOP-20 | REQ-INP-05, REQ-STA-02, REQ-STA-04, REQ-STA-05 and REQ-DMX-06 describe internals and fit better in `docs/DESIGN.md`. | Low | Open |
| LOP-21 | The specs describe axis values and event codes, but not which stick and direction they are on the real controller. | Low | Open |

## Factory

| Id | Point | Priority | Status |
| --- | --- | --- | --- |
| LOP-22 | Is the Raspberry Pi in productive use, and which Python version does it run? Needed before the first release. | Medium | Open |
| LOP-23 | HIL tests need a second Raspberry Pi and a second uDMX adapter. | Medium | Open |
| LOP-24 | VIDX is under Apache 2.0, but `udmx-pyusb` is under GPLv3. Clarify before publishing a release. | Medium | Open |
| LOP-25 | Build version 1 of the dashboard with requirements, tests and metrics. | Medium | Done in #14 |
| LOP-40 | Add metrics for releases, lead time and reviews to the dashboard. | Low | Open |
| LOP-26 | The automatic review cannot read replies to its comments and may repeat points that were already answered. | Low | Open |
| LOP-27 | ADR 0002 reconstructs why VIDX uses two processes. Sebastian has to confirm it. | Low | Open |
| LOP-53 | Whether the tests notice a wrong limit was measured once by hand, by putting small faults into the code. Decide whether a tool shall do this regularly, for example `mutmut` once a week. | Low | Open |
