# VIDX Software Architecture

## 1. System overview

Required behaviour is defined in [specs/](specs/README.md), modules and interfaces in [docs/DESIGN.md](docs/DESIGN.md). This document explains the running system around them.

VIDX is a Python application for controlling a DMX moving-head fixture with a Linux game controller. It reads Linux input events, keeps the latest controller values in shared memory, and repeatedly sends a 512-value DMX buffer through `pyudmx` to a USB DMX interface.

The current implementation controls one fixture at a time. The fixture profile and DMX start address are selectable at launch; fixture channel assignments live in `dmx.py`.

## 2. Runtime architecture

The main module creates a synchronized `multiprocessing.Array` of 12 C integers, wrapped by `SharedState`, and starts two child processes:

1. The input process runs `EvdevSource.run`, which opens `/dev/input/event4` and continuously reads evdev events.
2. `dmx_process` opens a `pyudmx.uDMXDevice`, initializes the fixture output, and runs the control loop.

The input process first writes the current axis values, then the changes of each complete controller report (`SYN_REPORT`); the DMX process reads all values on each iteration. `SharedState.read` holds the array lock while it copies, so each iteration works on a consistent snapshot.

```text
Game controller
      │ hardware events (e.g. Linux evdev)
      ▼
InputSource (inputs/) ── update(changes) ──► shared Array[12] (via SharedState)
                                  │ reads
                                  ▼
                            dmx_process
                                  │ send_multi_value(1, 512 values)
                                  ▼
                         pyudmx / USB DMX
                                  │ DMX512
                                  ▼
                         Moving-head fixture
```

The main process supervises both child processes. When the input process ends for any reason, the main process sets the `controller_lost` event, and the DMX loop then holds the position and switches the light off (`specs/002-safe-stop.md`, ADR 0003).

The DMX process retries a failed transmission every 0.3 s. When it has ended, or has sent nothing for 5 s although it should have, the main process kills both child processes and ends with exit code 1 (`specs/003-restart-and-recovery.md`, ADR 0004). There is no other coordinated shutdown.

## 3. Input processing and shared state

Control logic only knows hardware-neutral *semantic controls* (`tilt`, `pan`, `zoom`, `light_toggle`, ...). Hardware is isolated behind the `InputSource` interface (`inputs/base.py`): an adapter implements a blocking `run(state)` and calls `state.update(changes)` once per controller report. `inputs/evdev_source.py` (`EvdevSource`) owns the device path and the evdev-code-to-control maps and is the only module that imports `evdev` (lazily). `inputs/fake_source.py` replays scripted events for tests. `main.py` builds a source with `create_source(name, **options)` and runs `source.run` in the input process. The `Event code` column below describes the evdev adapter.

The input device path is fixed at `/dev/input/event4`. Axis events are copied directly into shared memory; values are not normalized, calibrated, or filtered beyond the dead zone applied later to pan and tilt.

| Shared index | Event code | Code comment | Current use |
|---:|---:|---|---|
| 0 | 1 | `ABS_Y` | `tilt` — Tilt movement |
| 1 | 0 | `ABS_Z` | `pan` — Pan movement |
| 2 | 4 | `ABS_RY` | `zoom` — Zoom movement |
| 3 | 5 | `ABS_RZ` | `aux_axis` — stored, unused |
| 4 | 304 | `BTN_SOUTH` | `action_1` — stored, unused |
| 5 | 305 | `BTN_EAST` | `action_2` — stored, unused |
| 6 | 307 | `BTN_NORTH` | `action_3` — stored, unused |
| 7 | 308 | `BTN_WEST` | `action_4` — stored, unused |
| 8 | 310 | `BTN_TL` | `light_toggle` — one-shot light toggle request |
| 9 | 311 | `BTN_TR` | `effect_toggle` — one-shot request; unused |
| 10 | none | none | `stick_centred` — set when pan and tilt were centred |
| 11 | none | none | `zoom_centred` — set when the zoom axis was centred |

The layout is defined once in `shared_state.py` (`SCHEMA`, `ControllerState`). `SharedState` serializes/deserializes the array under its lock (`read`, `write`, `set`, `update`) and `consume(name)` atomically reads and clears one-shot latch fields (`light_toggle`, `effect_toggle` and the two centring latches). Values are clamped to the schema range (axes 0–255, buttons 0/1). The array holds 12 slots.

The code uses numeric evdev event codes and some inline labels that do not match the conventional Linux axis names (for example, code 0 is conventionally `ABS_X`, not `ABS_Z`). The table preserves the implementation's comments while making the numeric values explicit.

The DMX process waits until shared indices 0 and 1 are both nonzero before entering its control loop. This is a simple startup gate, not a synchronization handshake; it can wait indefinitely if either axis remains zero.

In the loop, pan and tilt stay where they are until the stick was centred once, and zoom until its own axis was. The same applies again after an interruption of the DMX output of more than 2 s.

## 4. DMX output and channel mapping

`dmx_process` computes a `MovingHeadState` and sends the 512 values returned by `Fixture` with `send_multi_value(1, frame)`. The `Fixture` asks a `FixtureProfile` to encode the controls, then places its values at the configured 1-based address and zeros the rest of the universe. Transport always starts at universe channel 1.

The default `uking-zq02356` profile uses the layout below. Its startup frame sends 127 in all four pan/tilt slots, then live frames encode the current 16-bit positions. Channels are relative to the fixture: at start address 20, relative channel 1 is universe channel 20.

| DMX channel | Buffer index | Current behavior |
|---:|---:|---|
| 1 | 0 | Pan coarse byte |
| 2 | 1 | Pan fine byte |
| 3 | 2 | Tilt coarse byte |
| 4 | 3 | Tilt fine byte |
| 5 | 4 | Fixed at 127 (`XY_Speed`) |
| 6 | 5 | Zoom value, initially 0 |
| 7 | 6 | Fixed at 0; effect is not active |
| 8 | 7 | Dimmer: 255 when on, 0 when off |
| 9 | 8 | Unused, fixed at 0 |
| 10 | 9 | Red, fixed at 0 |
| 11 | 10 | Green, fixed at 0 |
| 12 | 11 | Blue, fixed at 0 |
| 13 | 12 | White: 255 when on, 0 when off |

These are buffer behaviors, not a universal fixture profile. The actual function of each channel depends on the connected fixture's DMX personality and must match its configured channel layout.

## 5. Movement and button behavior

### Pan and tilt

Pan and tilt accumulate fractional movement steps within `0x0000` to `0xFFFF`, starting at `0x7F00`. Each live frame uses the integer portion of the positions. The U'King profile splits each position into coarse and fine bytes for relative channels 1–4.

The joystick center is treated as 127 with a dead zone of ±10. Outside the dead zone, the position is updated once per control-loop iteration using a quadratic step:

```text
step = (distance beyond the dead-zone boundary)² × 0.05 + 0.1
```

For tilt, values above 137 decrement the position and values below 117 increment it. For pan, values above 137 increment the position and values below 117 decrement it. The loop sleeps for 0.1 seconds after each DMX send, giving a nominal update interval of about 100 ms (10 Hz), subject to processing and USB transfer time. This is per-iteration movement, not a time-normalized velocity calculation.

### Zoom

Zoom is an 8-bit value initialized to 0. Values above 137 increase it by `int((value - 137) * 0.2)`; values below 117 decrease it by `int((117 - value) * 0.2)`. The result is clamped to 0–255 and sent on channel 6. Zoom does not alter its value inside the dead zone.

### Light and other buttons

Each press of button code 310 sets shared index 8 to 1. The DMX process clears the flag and toggles `light_on`. The U'King profile sets relative channels 8 and 13 to 255 when on and 0 when off.

Button code 311 and action buttons are recorded but have no active DMX behavior.

## 6. Technology and hardware

- **Python 3** with the standard-library `multiprocessing`, `ctypes`, and `time` modules
- **python-evdev** for Linux input events
- **pyudmx** for the USB DMX interface
- **Linux** input subsystem and device nodes under `/dev/input`
- **USB DMX interface**, with the code expecting one controller discoverable by `pyudmx`
- **DMX moving-head fixture** configured to match the channel values above

`pyproject.toml` lists the Python dependencies and `uv.lock` pins their versions. The module `pyudmx` comes from the PyPI package `udmx-pyusb`.

## 7. Deployment

`start.sh` is a host-specific launcher. It changes directory to `/home/rpidmx/GIT/vidx`, activates `/home/rpidmx/python_venv/venv_vidx`, and runs `python main.py`. These paths must exist on the target machine.

`vidx.service` defines a simple systemd service whose `ExecStart` points to that launcher. It is enabled for `multi-user.target`, but currently has no explicit `User`, `Group`, `WorkingDirectory`, restart policy, or device dependency ordering beyond `After=multi-user.target`. Because the user/group directives are commented out, systemd runs the service as root by default. Review permissions and configure a dedicated service account and suitable udev rules before using a least-privilege deployment.

The launcher and unit are separate from the Python process architecture: systemd starts the shell script, which starts the main process; the main process then starts the input and DMX child processes.

## 8. Current limitations and operational considerations

- One hardcoded input device and one DMX interface/fixture are supported.
- Controller mappings, movement thresholds, and deployment paths are not configurable at launch.
- After the controller disconnects, the lamp stops and goes dark, but VIDX has to be restarted before the controller works again (DEV-01 in `specs/001-baseline.md`, which lists all known deviations).
- Startup waits indefinitely for nonzero pan and tilt inputs; no timeout or user-facing failure handling is implemented.
- VIDX recovers from DMX failures of up to 5 s. After longer ones it ends with an error, and has to be started again by hand until `vidx.service` does it (LOP-30). Messages go to the standard output only.
- There is no signal-driven shutdown path or explicit DMX device close in the control loop.
- DMX channel meanings are fixture-specific; incorrect mapping can produce unexpected fixture behavior.
- No emergency-stop action is implemented. An operator should retain a way to disable the fixture independently.

## 9. Extension points

To add a moving head or DMX personality, implement `FixtureProfile` in `dmx.py`: declare its channel count and startup state, and encode `MovingHeadState` as bytes in relative channel order (including any unused channels). Register it in `FIXTURE_PROFILES` to make it selectable with `--fixture`. Keep channel numbers, byte order, and hardware-specific defaults in the profile. For new controls, extend `MovingHeadState` and update the profiles that support them.
