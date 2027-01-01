# 0002: Two processes with shared state

Date: 2026-12-27. Status: Proposed, recorded from existing code

## Context

Reading the controller blocks until an event arrives. DMX output has to continue at a steady pace in the meantime. The original reasons for the design are not documented, so this record is a reconstruction for Sebastian to confirm.

## Options

1. Two processes that share the latest control values. This is what the code does.
2. Two threads in one process.
3. One loop that waits for input with a timeout and then sends.

## Decision

Keep option 1 for the baseline.

## Consequences

- The DMX loop always works with the latest values and never waits for input.
- A failure in one process does not reach the other, which causes DEV-01 to DEV-03. A supervisor or heartbeat has to be added in the change phase.
- SIL tests must start both processes to be meaningful.
- Options 2 and 3 can be reconsidered once the baseline tests exist.
