# 0004: The main process supervises the DMX output

Date: 2027-01-02. Status: Accepted when its pull request is merged

## Context

`specs/003-restart-and-recovery.md` requires VIDX to survive short failures of the DMX adapter, and to end with an error when the DMX process has ended or has sent nothing for 5 s. A USB transfer that never returns blocks the DMX process, so this process cannot notice it by itself.

The lamp may move only after the stick was centred. A short moment is enough, also between two cycles of the DMX loop, and only complete controller reports count.

## Options

For a hanging DMX process:

1. A systemd watchdog. It works only under systemd, and `start.sh` would have to pass the notifications on.
2. A thread in the DMX process. It may not run either when the USB library blocks the interpreter.
3. The main process checks a shared time that the DMX process moves forward with every success.

For centring:

1. The DMX loop checks the values in each cycle. It misses short moments.
2. The input process checks every report and sets a latch that stays until the DMX loop reads it.

## Decision

Option 3 for the output, option 2 for centring.

- The DMX process retries by itself (`dmx_output.py`). The main process only decides when to give up. It then kills both children, so that none keeps running.
- The shared time and `controller_lost` have no lock, because a killed process could keep it. `controller_lost` was a `multiprocessing.Event` (ADR 0003), which has one. The time uses the monotonic clock, which does not jump when the system time changes.
- The input process writes a controller report in one step at `SYN_REPORT`, so the DMX loop never sees half of one.

## Consequences

- VIDX ends by itself when the adapter stays away. Until `vidx.service` restarts it (LOP-30), somebody has to start it again.
- A child process that is stuck in the USB driver may survive the kill. The main process ends anyway, and systemd then cleans up.
- Starting the DMX process may take up to 30 s before the main process gives up, because Python starts slowly on a Raspberry Pi.
- If the main process itself is terminated, nobody supervises the output (DEV-06).
- The latches fit the two holds of spec 003. Waypoints (spec 004) need ordered button presses too and may replace them.
