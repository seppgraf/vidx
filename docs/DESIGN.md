# Software design

How the code is divided and how the parts work together. `ARCHITECTURE.md` covers processes, hardware and deployment. `specs/` holds the required behaviour, and this document refers to it instead of repeating it.

## Modules

| Module | Responsibility | Depends on |
| --- | --- | --- |
| `main.py` | Command line, starting and supervising the processes, movement calculation, DMX loop | `dmx`, `dmx_output`, `inputs`, `shared_state` |
| `dmx_output.py` | Opening the adapter, sending, retrying | `pyudmx` (imported in the DMX process) |
| `messages.py` | Status messages. A broken output stops nothing | Standard library only |
| `dmx.py` | Lamp state, fixture profiles, 512-channel frame | Standard library only |
| `shared_state.py` | Control names, value ranges, exchange between processes | Standard library only |
| `inputs/base.py` | Interface for input sources | Standard library only |
| `inputs/evdev_source.py` | Linux controller events to control names | `inputs.base`, `evdev` (imported in `run`) |
| `inputs/fake_source.py` | Scripted input for tests | `inputs.base` |

```mermaid
flowchart LR
    main --> inputs
    main --> shared_state
    main --> dmx
    main --> dmx_output
    dmx_output -.-> pyudmx
    inputs -.-> evdev
```

Dotted arrows are hardware libraries, imported only when the process needs them. `dmx` and `shared_state` know nothing about each other or about hardware. Keep it that way: it is what makes them testable.

## Interfaces

| Interface | Contract |
| --- | --- |
| `InputSource.run(state)` | Blocks. Passes on the values at start, then calls `state.update(changes)` once per complete controller report |
| `SharedState.update(changes)` | Writes a list of `(name, value)` under one lock. Limits each value to its range. For toggles, only a value other than 0 has an effect. Then sets `stick_centred` and `zoom_centred` if the values are in the dead zone |
| `SharedState.set(name, value)` | `update` with a single change |
| `SharedState.read(timeout)` | Returns a `ControllerState` snapshot taken under one lock. Raises `TimeoutError` if the lock is not free in time |
| `SharedState.consume(name, timeout)` | Returns whether a toggle was pending and clears it, under one lock. Same timeout |
| `controller_lost` | `Flag` from `shared_state`, without a lock, so that a killed process cannot block the others. The main process sets it once, when the input process has ended. It is never cleared |
| `output_deadline` | Shared time on the monotonic clock, without a lock. `DmxOutput` moves it forward. When it has passed, the main process ends VIDX |
| `DmxOutput.send(make_frame)` | Returns only after a successful transmission. Calls `make_frame` again for every attempt. Returns whether an interruption of more than 2 s has ended |
| `DmxOutput.nothing_to_send()` | Called while the DMX process waits on purpose, so that the wait does not count as an interruption |
| `FixtureProfile.encode(state)` | Returns `channel_count` bytes in fixture channel order |
| `Fixture.serialize(state)` | Returns 512 values with the profile output at the start address |
| `uDMXDevice.send_multi_value(channel, values)` | External. Raises `ValueError` if `open()` found no adapter. `open()` reports that only by returning `False`. A failed transfer raises `USBError`, which is an `OSError` |

## Data

- `ControllerState`: twelve integers, one per control and two latches for centring. `SCHEMA` in `shared_state.py` defines slot, kind and range. Kinds are axis (latest value), button (0 or 1) and latch (pending until consumed).
- `MovingHeadState`: pan and tilt with 16 bits, zoom with 8 bits, light on or off. Immutable, built once per cycle.
- `Fixture`: a profile plus a start address, checked on creation.

The DMX loop owns the current position. It keeps pan and tilt as floating point numbers so that slow movement adds up, and passes on the integer part.

## Sequence

```mermaid
sequenceDiagram
    participant C as Controller
    participant I as Input process
    participant S as SharedState
    participant D as DMX process
    participant U as uDMX adapter
    C->>I: current axis values
    I->>S: update(changes)
    D->>U: open, startup frame
    loop until pan and tilt are not 0
        D->>S: read
    end
    C->>I: events, SYN_REPORT
    I->>S: update(changes)
    loop every cycle
        alt controller_lost is set
            D->>D: keep position, light off
        else
            D->>S: read, consume(light_toggle, centring latches)
            D->>D: move what is not held
        end
        D->>U: send_multi_value(1, 512 values), again every 0.3 s until it succeeds
        D->>D: sleep 0.1 s
    end
```

## Seams for tests

| Seam | Unit | SIL |
| --- | --- | --- |
| Controller | Call `EvdevSource.translate` | Replacement `evdev` module that plays events |
| DMX adapter | `Mock` in place of `pyudmx` | Replacement `pyudmx` module that records frames |
| Time | Replace `main.sleep`, or `sleep` and `monotonic` in `dmx_output` | Real time, with tolerances |

The SIL tests in `tests/sil/` place replacement modules on `PYTHONPATH` and so run the unchanged program with both processes. The replacements record every access to a log that the tests evaluate.

## Known design limits

- `main.py` mixes start-up, movement calculation and output. Separating them is a candidate for the refactoring phase.
- The input source is fixed to `evdev` in `main()`, and its device path cannot be set from outside.
- The main process watches both child processes (ADR 0003 and 0004). Nobody watches the main process. See DEV-03 and DEV-06 in `specs/001-baseline.md`.
