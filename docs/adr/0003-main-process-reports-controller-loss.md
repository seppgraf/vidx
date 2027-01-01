# 0003: The main process reports a lost controller

Date: 2027-01-02. Status: Accepted when its pull request is merged

## Context

`specs/002-safe-stop.md` requires the DMX loop to react within 0.3 s when the input process ends for any reason, including being killed. Neither child process could see the end of the other.

## Options

1. The input process sets a flag before it ends. A killed process cannot do that.
2. The input process sends a regular heartbeat. It blocks while it waits for events, so it would need a second thread, and a heartbeat needs a timeout.
3. The main process, which already waits for the input process, sets an event when that wait returns.

## Decision

Option 3. The event is set once and never cleared, because VIDX has to be restarted after a loss.

The DMX loop also waits at most 0.05 s for the lock of the shared state. A process killed while holding that lock never releases it. If the time runs out, the lamp holds its position for that cycle.

## Consequences

- There is no inactivity timeout, so a stick held still keeps moving the lamp (REQ-STP-07).
- If the main process itself is terminated, nobody reports the loss (DEV-06).
- Automatic reconnection would have to replace the event with a state that can change back.
