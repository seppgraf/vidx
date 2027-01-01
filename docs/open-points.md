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
| LOP-29 | Lamp test of the safe stop by Sebastian on the real hardware. | High | Open |
| LOP-06 | Automatic reconnection after a controller loss needs its own spec. | Medium | Open |
| LOP-07 | It is not known how long Linux takes to report a wireless controller that is out of range or has an empty battery. Until then the lamp can keep moving, and the safe stop does not cover this time. Measure it on the real controller. | High | Open |

## Behaviour of VIDX

| Id | Point | Priority | Status |
| --- | --- | --- | --- |
| LOP-08 | If only the main process is terminated, the other two keep controlling the lamp. There is no orderly shutdown (DEV-06). | High | Open |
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

## Specification

| Id | Point | Priority | Status |
| --- | --- | --- | --- |
| LOP-18 | Operation on the Raspberry Pi (`vidx.service`, `start.sh`, restart after a failure) is not specified. | Medium | Open |
| LOP-19 | The lamp moves to its start position when VIDX starts. The spec gives the values but does not name this movement. | Low | Open |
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
