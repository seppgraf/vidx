# VIDX Software Architecture

## 1. System overview

VIDX is a Python application for controlling a DMX moving-head fixture with a Linux game controller. It reads Linux input events, keeps the latest controller values in shared memory, and repeatedly sends a 512-value DMX buffer through `pyudmx` to a USB DMX interface.

The current implementation is a small, single-fixture application. Device paths, input mappings, movement thresholds, and fixture channel assignments are hardcoded in `main.py`; there is no configuration file or automatic device discovery.

## 2. Runtime architecture

The main module creates a synchronized `multiprocessing.Array` of 20 C integers and starts two child processes:

1. `input_process` opens `/dev/input/event4` and continuously reads evdev events.
2. `dmx_process` opens a `pyudmx.uDMXDevice`, initializes the fixture output, and runs the control loop.

The processes share the array directly. The input process writes each input value as its event arrives; the DMX process reads those values on each iteration. `multiprocessing.Array` uses its default synchronization lock for individual accesses, but the DMX process does not take a consistent snapshot across all indices.

```text
Game controller
      │ hardware events (e.g. Linux evdev)
      ▼
InputSource (inputs/) ── set(control) ──► shared Array[10] (via SharedState)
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

The main process joins both children. There is no coordinated shutdown protocol; both child processes are expected to keep running.

## 3. Input processing and shared state

Control logic only knows hardware-neutral *semantic controls* (`tilt`, `pan`, `zoom`, `light_toggle`, ...). Hardware is isolated behind the `InputSource` interface (`inputs/base.py`): an adapter implements a blocking `run(state)` and calls `state.set(control, value)`. `inputs/evdev_source.py` (`EvdevSource`) owns the device path and the evdev-code-to-control maps and is the only module that imports `evdev` (lazily). `inputs/fake_source.py` replays scripted events for tests. `main.py` builds a source with `create_source(name, **options)` and runs `source.run` in the input process. The `Event code` column below describes the evdev adapter.

The input device path is fixed at `/dev/input/event4`. Axis events are copied directly into shared memory; values are not normalized, calibrated, or filtered beyond the dead zone applied later to pan and tilt.

| Shared index | Event code | Code comment | Current use |
|---:|---:|---|---|
| 0 | 1 | `ABS_Y` | `tilt` — Tilt movement |
| 1 | 0 | `ABS_Z` | `pan` — Pan movement |
| 2 | 4 | `ABS_RY` | `zoom` — Zoom movement |
| 3 | 5 | `ABS_RZ` | `aux_axis` — stored, unused |
| 4 | 304 | `BTN_SOUTH` | `action_1` — stored, unused |
| 5 | 305 | `BTN_EAST` | `action_2` — stored, unused |
| 6 | 307 | `BTN_NORTH` | `action_3` — stored; related toggle code is disabled |
| 7 | 308 | `BTN_WEST` | `action_4` — stored, unused |
| 8 | 310 | `BTN_TL` | `light_toggle` — one-shot light toggle request |
| 9 | 311 | `BTN_TR` | `effect_toggle` — one-shot request; handler is disabled |

The layout is defined once in `shared_state.py` (`SCHEMA`, `ControllerState`). `SharedState` serializes/deserializes the array under its lock (`read`, `write`, `set`) and `consume(name)` atomically reads and clears one-shot latch fields (`light_toggle`, `effect_toggle`). Values are clamped to the schema range (axes 0–255, buttons 0/1). The array holds 10 slots.

The code uses numeric evdev event codes and some inline labels that do not match the conventional Linux axis names (for example, code 0 is conventionally `ABS_X`, not `ABS_Z`). The table preserves the implementation's comments while making the numeric values explicit.

The DMX process waits until shared indices 0 and 1 are both nonzero before entering its control loop. This is a simple startup gate, not a synchronization handshake; it can wait indefinitely if either axis remains zero. The `Barrier` created in `__main__` is unused.

## 4. DMX output and channel mapping

`dmx_process` builds a 512-element list and calls `send_multi_value(1, cv)`. The code treats `cv[0]` as DMX channel 1, so channel number is list index plus one. It initially sends pan and tilt values of 127 in all four coarse/fine slots, then sends the live 16-bit pan and tilt values during each loop.

| DMX channel | Buffer index | Current behavior |
|---:|---:|---|
| 1 | 0 | Pan coarse byte |
| 2 | 1 | Pan fine byte |
| 3 | 2 | Tilt coarse byte |
| 4 | 3 | Tilt fine byte |
| 5 | 4 | Fixed at 127 (`XY_Speed`) |
| 6 | 5 | Zoom value, initially 0 |
| 7 | 6 | Initially 0; effect handler is disabled; set to 0 when light turns off |
| 8 | 7 | Dimmer: 255 when on, 0 when off |
| 9 | 8 | Not set by current logic |
| 10 | 9 | Set to 0 when light turns off; otherwise not set by active logic |
| 11 | 10 | Set to 0 when light turns off; otherwise not set by active logic |
| 12 | 11 | Set to 0 when light turns off; otherwise not set by active logic |
| 13 | 12 | 255 when light turns on, 0 when off; inline code comment calls this white |

These are buffer behaviors, not a universal fixture profile. The actual function of each channel depends on the connected fixture's DMX personality and must match its configured channel layout.

## 5. Movement and button behavior

### Pan and tilt

Pan and tilt use the `high_res` helper to retain a 16-bit value from `0x0000` to `0xFFFF`. Both are initialized to `0x7F00`, which emits coarse byte 127 and fine byte 0 once the live control loop begins. The helper clamps increments and decrements to that range, and `mh_pan_tilt` splits each value into high and low bytes for DMX channels 1–4.

The joystick center is treated as 127 with a dead zone of ±10. Outside the dead zone, the position is updated once per control-loop iteration using a quadratic step:

```text
step = (distance beyond the dead-zone boundary)² × 0.05 + 0.1
```

For tilt, values above 137 decrement the position and values below 117 increment it. For pan, values above 137 increment the position and values below 117 decrement it. The loop sleeps for 0.1 seconds after each DMX send, giving a nominal update interval of about 100 ms (10 Hz), subject to processing and USB transfer time. This is per-iteration movement, not a time-normalized velocity calculation.

### Zoom

Zoom is an 8-bit value initialized to 0. Values above 137 increase it by `int((value - 137) * 0.2)`; values below 117 decrease it by `int((117 - value) * 0.2)`. The result is clamped to 0–255 and sent on channel 6. Zoom does not alter its value inside the dead zone.

### Light and other buttons

Each press of button code 310 sets shared index 8 to 1. The DMX process clears the flag and toggles its local `light_on` state: on sets channels 8 and 13 to 255; off clears channels 7–8 and 10–13. As a result, turning the light on does not explicitly initialize channels 7 or 10–12.

The code that would use button code 311 for an effect and index 6 for a red-light toggle is guarded by `if False`, so those actions are currently disabled. Indices 4, 5, and 7 are recorded but have no active behavior.

## 6. Technology and hardware

- **Python 3** with the standard-library `multiprocessing`, `ctypes`, and `time` modules
- **python-evdev** for Linux input events
- **pyudmx** for the USB DMX interface
- **Linux** input subsystem and device nodes under `/dev/input`
- **USB DMX interface**, with the code expecting one controller discoverable by `pyudmx`
- **DMX moving-head fixture** configured to match the channel values above

The source imports additional evdev symbols that are not used in the active implementation. There is no dependency manifest in the repository; the README lists `evdev` and `pyudmx` as Python dependencies.

## 7. Deployment

`start.sh` is a host-specific launcher. It changes directory to `/home/rpidmx/GIT/vidx`, activates `/home/rpidmx/python_venv/venv_vidx`, and runs `python main.py`. These paths must exist on the target machine.

`vidx.service` defines a simple systemd service whose `ExecStart` points to that launcher. It is enabled for `multi-user.target`, but currently has no explicit `User`, `Group`, `WorkingDirectory`, restart policy, or device dependency ordering beyond `After=multi-user.target`. Because the user/group directives are commented out, systemd runs the service as root by default. Review permissions and configure a dedicated service account and suitable udev rules before using a least-privilege deployment.

The launcher and unit are separate from the Python process architecture: systemd starts the shell script, which starts the main process; the main process then starts the input and DMX child processes.

## 8. Current limitations and operational considerations

- One hardcoded input device and one DMX interface/fixture are supported.
- Controller and DMX channel mappings, thresholds, and deployment paths are not configurable.
- Startup waits indefinitely for nonzero pan and tilt inputs; no timeout or user-facing failure handling is implemented.
- Device-open errors, disconnections, DMX-send failures, and child-process failures are not recovered or reported through a structured logging system.
- There is no signal-driven shutdown path or explicit DMX device close in the control loop.
- DMX channel meanings are fixture-specific; incorrect mapping can produce unexpected fixture behavior.
- No emergency-stop action is implemented. An operator should retain a way to disable the fixture independently.

## 9. Extension points

The implementation can be extended by making the input path and event mappings configurable, defining fixture profiles for channel assignments, adding structured process shutdown and device error handling, and implementing currently disabled button handlers. Any changes to shared indices should be reflected in the input mapping, DMX logic, and this document.
