# Software design

How the code is divided and how the parts work together. `ARCHITECTURE.md` covers processes, hardware and deployment. `specs/` holds the required behaviour, and this document refers to it instead of repeating it.

## Modules

| Module | Responsibility | Depends on |
| --- | --- | --- |
| `main.py` | Command line, starting the processes, movement calculation, DMX loop | `dmx`, `inputs`, `shared_state`, `pyudmx` (imported in the DMX process) |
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
    main -.-> pyudmx
    inputs -.-> evdev
```

Dotted arrows are hardware libraries, imported only when the process needs them. `dmx` and `shared_state` know nothing about each other or about hardware. Keep it that way: it is what makes them testable.

## Interfaces

| Interface | Contract |
| --- | --- |
| `InputSource.run(state)` | Blocks, and calls `state.set(name, value)` for each control change |
| `SharedState.set(name, value)` | Limits the value to its range. For toggles, only a value other than 0 has an effect |
| `SharedState.read(timeout)` | Returns a `ControllerState` snapshot taken under one lock. Raises `TimeoutError` if the lock is not free in time |
| `SharedState.consume(name, timeout)` | Returns whether a toggle was pending and clears it, under one lock. Same timeout |
| `controller_lost` | `multiprocessing.Event`. The main process sets it once, when the input process has ended. It is never cleared |
| `FixtureProfile.encode(state)` | Returns `channel_count` bytes in fixture channel order |
| `Fixture.serialize(state)` | Returns 512 values with the profile output at the start address |
| `uDMXDevice.send_multi_value(channel, values)` | External. Raises `ValueError` if `open()` found no adapter. `open()` reports that only by returning `False`, which VIDX does not check |

## Data

- `ControllerState`: ten integers, one per control. `SCHEMA` in `shared_state.py` defines slot, kind and range. Kinds are axis (latest value), button (0 or 1) and latch (pending until consumed).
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
    D->>U: open, startup frame
    loop until pan and tilt are not 0
        D->>S: read
    end
    C->>I: event
    I->>S: set(name, value)
    loop every cycle
        alt controller_lost is set
            D->>D: keep position, light off
        else
            D->>S: read, consume(light_toggle)
            D->>D: move
        end
        D->>U: send_multi_value(1, 512 values)
        D->>D: sleep 0.1 s
    end
```

## Seams for tests

| Seam | Unit | SIL |
| --- | --- | --- |
| Controller | Call `EvdevSource.translate` | Replacement `evdev` module that plays events |
| DMX adapter | `Mock` in place of `pyudmx` | Replacement `pyudmx` module that records frames |
| Time | Replace `main.sleep` | Real time, with tolerances |

The SIL tests in `tests/sil/` place replacement modules on `PYTHONPATH` and so run the unchanged program with both processes. The replacements record every access to a log that the tests evaluate.

## Planned: waypoints

Not implemented yet. This is the design for `specs/004-waypoints.md`, decided in [ADR 0005](adr/0005-controller-reports-and-pure-control.md). It builds on the implementation of `specs/003-restart-and-recovery.md`, which adds `dmx_output.py` and the supervision in `main()`. The implementation moves this section into the sections above and updates `ARCHITECTURE.md`.

### Modules

| Module | Responsibility | Depends on |
| --- | --- | --- |
| `shared_state.py` | Control names, value ranges, `ControllerReport`, `ControllerLink` in place of `SharedState` | Standard library only |
| `control.py` (new) | `LampControl`: modes, holds, movement, zoom, light, draft. No hardware, processes, files or clock | `dmx` (lamp state), `shared_state` (report), `route` (geometry) |
| `route.py` (new) | `Route`: checked waypoints and positions along them. Reading and writing the route file, `RouteSaver`, body of the saving process | Standard library only |
| `main.py` | Command line, processes, DMX loop, messages | All of them |

### Interfaces

| Interface | Contract |
| --- | --- |
| `ControllerLink.update(changes, at, events_lost=False)` | Input process. Takes all changes of one report with its time and sends one `ControllerReport` if a value changed or events were lost. Limits values as in REQ-STA-01. For values read at start or after lost events, `at` is the time of reading |
| `ControllerLink.read()` | DMX process. Returns all waiting reports in order, and never waits. After the input process has ended, it returns the remaining reports and then an empty list, and never raises an error because of that (needs a unit test) |
| `LampControl.begin(reports, now)` | Called until it returns `True`: pan and tilt are known, and the control loop begins. The five buttons of REQ-WPT-01 have to be pressed again if they are held then. Presses of the light button until then are kept as one press (REQ-LGT-02) |
| `LampControl.step(reports, now)` | One cycle. Returns the `MovingHeadState` to send |
| `LampControl.sent(at)` | Called after each successful transmission with its time. Returns the messages to print and, if there is one, the draft to save. Handles a late transmission, see below |
| `LampControl.saved(error)` | The result of a save, `None` for success |
| `LampControl.controller_lost()` | Holds the lamp with the light off for good. `step` then changes nothing |
| `Route.at(distance)` | Position after this many steps from the start, limited to both ends |
| `load_route(path, fixture_name)` | Returns the `Route`, or `None` if there is no file. Raises `ValueError` with the reason if it is not valid. Called once in `main()`, before the processes start |
| `RouteSaver.start(route)`, `RouteSaver.poll()` | DMX process. Passes the route to the saving process. `poll` returns the result once and never waits. If the saving process has ended, the result is an error |
| `save_routes(requests, results, path)` | Body of the saving process, which `main()` starts first and ends with the others |

### Data

- `ControllerReport`: time of the `SYN_REPORT` from the kernel on the monotonic clock, pan, tilt and zoom (or unknown), the set of held buttons, `events_lost`. It is a complete snapshot, so presses and releases are the differences between two reports.
- The mode, the endpoint, the draft and the running hold times form one immutable value. Going back to an earlier mode means keeping the earlier value.
- In Approach and Playback, the position is a distance along a `Route`. The approach is a route of two points. If the lamp is already at the endpoint, no `Route` is built and `LampControl` enters Playback at once (REQ-WPT-26, needs a unit test). The commanded position is the integer part, so it is less than 1 step away from the line (REQ-WPT-32).

### One cycle

```mermaid
sequenceDiagram
    participant I as Input process
    participant L as ControllerLink
    participant M as DMX loop
    participant C as LampControl
    participant O as DmxOutput
    I->>L: update(changes) after SYN_REPORT
    M->>L: read
    M->>C: step(reports, now)
    C-->>M: lamp state
    M->>O: send frame
    O-->>M: time of transmission
    M->>C: sent(time)
    C-->>M: messages, draft to save
    M->>M: print, start or poll RouteSaver
```

Rules inside `step`:

1. Reports and expiring hold times are handled in the order of their times. Whether the stick was centred when 0.5 s were reached is therefore decided with the values of that moment.
2. Presses in one report count as simultaneous. An axis value in the same report as a press counts as reported after it.
3. After that, the lamp moves once for the time since the previous cycle. Time before a late transmission does not count, nor does time before the moment that allowed the movement: the start of the approach, or the end of a hold (REQ-WPT-36). In Manual and Programming, movement stays per cycle as in 001.
4. If the last transmission was more than 0.3 s ago, the rules for a late transmission apply already in `step`.

**Late transmission.** When `sent(at)` comes more than 0.3 s after the previous one, it does not matter when the delay began. `LampControl` then:

1. goes back to the mode, draft and hold times from before the cycle, and handles the reports of this cycle again without the presses made after the previous transmission. Position, zoom and light keep their values.
2. changes Approach to Ready, and holds Playback until the stick has been centred (REQ-WPT-34).
3. remembers `at`. Presses of the five buttons up to this time are ignored, also in reports that are read only in later cycles (REQ-WPT-35).
4. after more than 2 s, also starts both holds of REQ-OUT-02.

For every hold that starts here, centring counts only from the values valid at `at`. Older reports that are still waiting only update the values. A stick that was centred during the interruption and is deflected at its end therefore does not move the lamp.

The wait in `begin` is not a delay, as with `DmxOutput.nothing_to_send()`: the time counts from the moment `begin` returns `True`. A late startup frame does count (REQ-OUT-02).

**Lost events.** `EvdevSource` reads the current values after `SYN_DROPPED` and passes them on with `events_lost`. `LampControl` keeps the times of these reports and decides between REQ-WPT-17 and REQ-WPT-18. Switching the clock of the device at start can itself cause a `SYN_DROPPED`, so `EvdevSource` does this before it reads the first values, and does not report it as a loss.

`controller_lost` is checked again for every attempt to send, as in 003 (REQ-OUT-06).

### Saving

The saving process writes a temporary file in the folder of the route file, flushes it to the storage, replaces the route file in one step and then flushes the folder. The save has succeeded once the file is replaced. If only the last flush fails, VIDX prints a warning, because the old content is already gone.

The main process starts the saving process before the others and then closes its own copy of the result pipe. The DMX process therefore notices when the saving process has ended, and reports a failed save.

### Seams for tests

| Seam | Unit | SIL |
| --- | --- | --- |
| Time | `now` and the times in the reports are arguments | Real time |
| Storage | Temporary folder, and `os.fsync` or `os.replace` that fails | Replacement that delays `os.fsync` by 2 s |
| Kill during a save | Separate process that is killed before and after each step | |

### Order of work

1. 003 is merged.
2. One pull request replaces `SharedState` with `ControllerLink` and moves movement and holds into `control.py`. Behaviour stays the same, and the existing SIL tests show it. `begin` therefore still waits as in REQ-SYS-04.
3. One pull request adds waypoints, route file, REQ-WPT-17, REQ-WPT-18 and the operating manual, and replaces REQ-SYS-04 with REQ-WPT-14.

Both need a lamp test by Sebastian.

## Known design limits

- `main.py` mixes start-up, movement calculation and output. Separating them is a candidate for the refactoring phase.
- The input source is fixed to `evdev` in `main()`, and its device path cannot be set from outside.
- The main process watches only the input process (ADR 0003). Nobody watches the DMX process or the main process. See DEV-02, DEV-03 and DEV-06 in `specs/001-baseline.md`.
