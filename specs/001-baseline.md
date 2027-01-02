# 001: Baseline behaviour

Status: approved when pull request 7 is merged

This spec describes what the code at commit `479ea75` does. It was derived from the code, not from intentions. The baseline tests will hold this behaviour in place before anything is changed.

## Terms

- **Axis value**: controller position from 0 to 255. The code assumes a centre of 127.
- **Dead zone**: range of axis values around the centre in which nothing moves. REQ-MOV-01 to REQ-MOV-03 define it.
- **Deflection**: how far an axis value is outside the dead zone: `value - DEAD_ZONE_MAX` above it, `DEAD_ZONE_MIN - value` below it, and 0 inside.
- **Cycle**: one pass of the DMX loop. It lasts the 0.1 s wait from REQ-DMX-07 plus the time for calculation and USB transfer. Today there is a lower limit of 0.1 s but no upper limit (DEV-07).
- **Position**: 16-bit pan or tilt target from 0 to 65535.

## Input

| Id | Requirement | Source | Level |
| --- | --- | --- | --- |
| REQ-INP-01 | VIDX shall map evdev axis codes 0 to pan, 1 to tilt, 4 to zoom and 5 to `aux_axis`. | `inputs/evdev_source.py` `ABS_CODES` | Unit |
| REQ-INP-02 | VIDX shall map evdev key codes 304, 305, 307 and 308 to `action_1` to `action_4`, 310 to `light_toggle` and 311 to `effect_toggle`. | `inputs/evdev_source.py` `KEY_CODES` | Unit |
| REQ-INP-03 | VIDX shall ignore every other event type and code. | `EvdevSource.translate` | Unit |
| REQ-INP-04 | VIDX shall read the controller from `/dev/input/event4`. | `EvdevSource.__init__` | SIL |
| REQ-INP-05 | An unknown input source name shall be rejected with an error that lists the available sources. | `inputs/__init__.py` `create_source` | Unit |

## Shared state

| Id | Requirement | Source | Level |
| --- | --- | --- | --- |
| REQ-STA-01 | Axis values shall be limited to 0 to 255, and button and toggle values to 0 to 1. | `shared_state.py` `_clamp` | Unit |
| REQ-STA-02 | A reader shall get a consistent snapshot of all controls. | `SharedState.read` | Unit |
| REQ-STA-03 | A press of `light_toggle` or `effect_toggle` shall stay pending until it is consumed, even after the button is released. | `SharedState.set` | Unit |
| REQ-STA-04 | Consuming a pending press shall report it once and clear it in the same step. | `SharedState.consume` | Unit |
| REQ-STA-05 | Values written by the input process shall be visible in the DMX process. | `SharedState` | Unit |

## Pan and tilt

| Id | Requirement | Source | Level |
| --- | --- | --- | --- |
| REQ-MOV-01 | VIDX shall have a dead zone from `DEAD_ZONE_MIN` to `DEAD_ZONE_MAX`, both included, in which pan and tilt shall not move. | `main.py` `axis_distance` | Unit |
| REQ-MOV-02 | `DEAD_ZONE_MIN` shall be the axis value 117. | `main.py` `axis_distance` | Unit |
| REQ-MOV-03 | `DEAD_ZONE_MAX` shall be the axis value 137. | `main.py` `axis_distance` | Unit |
| REQ-MOV-04 | While the pan axis value is above `DEAD_ZONE_MAX`, VIDX shall increase the pan position. | `main.py` `dmx_process` | SIL |
| REQ-MOV-05 | While the pan axis value is below `DEAD_ZONE_MIN`, VIDX shall decrease the pan position. | `main.py` `dmx_process` | SIL |
| REQ-MOV-06 | While the tilt axis value is above `DEAD_ZONE_MAX`, VIDX shall decrease the tilt position. | `main.py` `dmx_process` | SIL |
| REQ-MOV-07 | While the tilt axis value is below `DEAD_ZONE_MIN`, VIDX shall increase the tilt position. | `main.py` `dmx_process` | SIL |
| REQ-MOV-08 | Outside the dead zone, the pan and tilt positions shall change by `deflection² × 0.05 + 0.1` per cycle. Fractions add up over the cycles, and only the whole number is sent. | `main.py` `move_axis` | Unit |
| REQ-MOV-09 | Pan and tilt positions shall stay within 0 to 65535. | `main.py` `move_axis` | Unit |
| REQ-MOV-10 | Pan and tilt shall start from position 32512 (0x7F00) when the control loop begins. | `dmx.py` `MovingHeadState` | SIL |

## Zoom

| Id | Requirement | Source | Level |
| --- | --- | --- | --- |
| REQ-ZOM-01 | The evdev axis with code 4 shall control the zoom channel of the fixture. | `inputs/evdev_source.py` `ABS_CODES`, `main.py` `dmx_process` | SIL |
| REQ-ZOM-02 | While the zoom axis value is above `DEAD_ZONE_MAX`, VIDX shall increase zoom by the step in REQ-ZOM-05. | `main.py` `dmx_process` | SIL |
| REQ-ZOM-03 | While the zoom axis value is below `DEAD_ZONE_MIN`, VIDX shall decrease zoom by the step in REQ-ZOM-05. | `main.py` `dmx_process` | SIL |
| REQ-ZOM-04 | While the zoom axis value is in the dead zone, zoom shall not change. | `main.py` `dmx_process` | SIL |
| REQ-ZOM-05 | The zoom step per cycle shall be `deflection × 0.2` without its decimal places. Deflections below 5 therefore give a step of 0 (DEV-08). | `main.py` `dmx_process` | SIL |
| REQ-ZOM-06 | Zoom shall stay within 0 to 255. | `main.py` `dmx_process` | SIL |
| REQ-ZOM-07 | Zoom shall start from 0 when the control loop begins. | `dmx.py` `MovingHeadState` | SIL |

## Light

| Id | Requirement | Source | Level |
| --- | --- | --- | --- |
| REQ-LGT-01 | The light shall be off at start. | `dmx.py` `MovingHeadState` | SIL |
| REQ-LGT-02 | If `light_toggle` was pressed at least once since the previous cycle, VIDX shall switch the light between on and off once. Presses before the first cycle count as one press. | `main.py` `dmx_process` | SIL |

## DMX output

| Id | Requirement | Source | Level |
| --- | --- | --- | --- |
| REQ-DMX-01 | Every transmission shall contain 512 values, starting at universe channel 1. | `main.py` `dmx_process` | SIL |
| REQ-DMX-02 | The fixture values shall begin at the configured start address, and every other channel shall be 0. | `dmx.py` `Fixture.serialize` | Unit |
| REQ-DMX-03 | A start address at which the fixture does not fit into 512 channels shall be rejected with the valid range. | `dmx.py` `Fixture.__post_init__` | Unit |
| REQ-DMX-04 | Profile `uking-zq02356` shall send 13 channels: pan high and low byte, tilt high and low byte, 127, zoom, 0, dimmer, 0, 0, 0, 0, white. | `dmx.py` `UKingZQ02356` | Unit |
| REQ-DMX-05 | Dimmer and white shall be 255 when the light is on and 0 when it is off. | `dmx.py` `UKingZQ02356` | Unit |
| REQ-DMX-06 | A profile whose output does not match its declared channel count shall be rejected. | `dmx.py` `Fixture.serialize` | Unit |
| REQ-DMX-07 | The control loop shall wait 0.1 s after each transmission. | `main.py` `dmx_process` | SIL |

## Start

| Id | Requirement | Source | Level |
| --- | --- | --- | --- |
| REQ-SYS-01 | VIDX shall accept `--fixture` (default `uking-zq02356`) and `--dmx-address` (default 1). | `main.py` `main` | Unit |
| REQ-SYS-02 | An unknown fixture or an invalid address shall end the program with exit code 2 before any hardware is opened. | `main.py` `main` | SIL |
| REQ-SYS-03 | After opening the adapter, VIDX shall send one startup frame with 127 in all four pan and tilt channels and the light off. | `main.py` `dmx_process` | SIL |
| REQ-SYS-04 | After the startup frame, VIDX shall send nothing until pan and tilt both have a value other than 0. | `main.py` `dmx_process` | SIL |

## Known deviations

These behaviours exist today and are probably not wanted. "Observed" means seen in the whole program with simulated hardware. Where the wanted behaviour is clear, a test marked as an expected failure describes it. The fixes follow after the baseline is complete.

| Id | What happens today | Evidence |
| --- | --- | --- |
| DEV-01 | After the controller disconnects, VIDX does not reconnect. Controller input stays dead until VIDX is restarted. At the baseline the lamp also kept moving with the light on, which [002-safe-stop.md](002-safe-stop.md) has fixed. | Observed |
| DEV-02 | At the baseline, the DMX process ended with an error when the DMX adapter was missing at start or lost during operation, but VIDX kept running without output. [003-restart-and-recovery.md](003-restart-and-recovery.md) has fixed this: VIDX recovers from short failures and ends with an error after longer ones. Until LOP-30, nothing starts it again. | Observed |
| DEV-03 | When the controller is missing at start, VIDX sends the startup frame and then waits forever. | Observed |
| DEV-04 | If pan or tilt is held exactly at 0 at start, the control loop does not begin. | Observed |
| DEV-05 | The startup frame uses position 32639 and the control loop starts at 32512, so the lamp makes a small jump. | Observed |
| DEV-06 | There is no orderly shutdown. The adapter is not closed, and the last DMX state is not reset. If only the main process is terminated, the input and DMX processes keep running and keep controlling the lamp. | Observed |
| DEV-07 | Movement is per cycle, not per second. Slower USB transfers make the lamp slower. | Code |
| DEV-08 | Zoom does not react from 113 to 141, a wider dead zone than for pan and tilt, because small steps are truncated to 0. | Calculated |
| DEV-09 | Full deflection moves 696.3 steps per cycle in one direction and 684.55 in the other, because the dead zone is not centred in the 0 to 255 range. | Calculated |
| DEV-10 | `action_1` to `action_4`, `aux_axis` and `effect_toggle` are recorded but have no effect. | Code |
| DEV-11 | VIDX checks neither the device nor its value range. Axis values outside 0 to 255 are cut to the limits and move the lamp at full speed. | Observed |
| DEV-12 | The control loop starts only after pan and tilt have both reported a value other than 0 (REQ-SYS-04). Until then the light button has no visible effect. | Observed |

## Decisions

Answers from Sebastian on 2026-12-27 and 2027-01-01.

- The tilt direction in REQ-MOV-06 and REQ-MOV-07 is right as it is.
- The speed at full deflection is right. It takes about 9.4 s from one pan limit to the other.
- When the controller disconnects (DEV-01), pan, tilt and zoom shall hold their position and the light shall go off. [002-safe-stop.md](002-safe-stop.md) specifies this.
