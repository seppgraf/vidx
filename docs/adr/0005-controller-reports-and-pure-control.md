# 0005: Ordered controller reports and one pure control module

Date: 2027-01-02. Status: Accepted when its pull request is merged

## Context

`specs/004-waypoints.md` needs things that the shared state cannot deliver, because it keeps only the latest value of each control:

- every press, in order, also when it is shorter than a cycle (REQ-WPT-02)
- the time a button was held, and where the stick was at that moment (REQ-WPT-06, REQ-WPT-08, REQ-WPT-16)
- every short deflection that cancels an approach (REQ-WPT-25)

It also needs a state machine with six modes, and a save that never delays the DMX output (REQ-WPP-10).

`specs/003-restart-and-recovery.md` is implemented at the same time, with ADR 0004. This record builds on its `DmxOutput`, its supervision and its use of `SYN_REPORT`, and replaces its latches for centring.

## Options

How input reaches the DMX process:

1. **More latches in the shared state.** Smallest step for 003. Latches have no order and no times, so 004 would need a ring buffer with its own lock.
2. **State machine in the input process.** It sees every event, but it blocks while it waits for one. Hold times, arrival at the endpoint and DMX interruptions happen without an event, and the position would have two owners.
3. **`multiprocessing.Queue`.** Ordered, but it sends from a second thread and shares a lock. An input process killed while holding that lock could block later reads.
4. **A one-way pipe with one small record per controller report.** Ordered, with times and without a lock. The state machine stays where the position is.

Where the route is saved:

1. **In the DMX loop.** A slow SD card stops the output.
2. **In the main process.** It supervises the DMX output and must not block either.
3. **In a thread of the DMX process.** The loop continues, but Linux cannot end a process while one of its threads waits for a storage device that hangs. The DMX process would then keep the adapter open and block the restart.
4. **In a small process of its own**, started and supervised by the main process.

## Decision

**Input: option 4.** After each `SYN_REPORT` that changed something, the input process writes one record of 20 bytes or less: time, pan, tilt and zoom (each may be unknown), the buttons held, and whether events were lost before it. The DMX loop reads all waiting records in each cycle. Linux writes such small records completely or not at all, so a killed input process leaves no half record and no lock behind (REQ-STP-09).

**Control: one module without hardware, processes or clock.** `control.py` owns position, zoom, light, mode, draft and all holds, including those of 003. It gets the records and the time as arguments. `main.py` only connects it to the pipe and to `DmxOutput`.

**An action counts only once its frame was sent in time.** REQ-WPT-35 ignores presses between two transmissions that are more than 0.3 s apart. Whether that is the case is known only after the second one. Messages and saving therefore follow the transmission. If it came too late, the control goes back to the mode before the cycle, cancels an approach, holds playback, and ignores all presses up to the time of the late transmission, including those still waiting in the pipe. Position, zoom and light keep their values, as 003 requires.

**Saving: option 4.** The process waits for a route, writes it and answers. It starts before the adapter is opened, so it never holds the adapter. There is never more than one save at a time, and the DMX loop asks in each cycle whether the answer is there. When VIDX ends, the main process ends this process like the others, but does not wait for it longer than REQ-OUT-03 and REQ-OUT-04 allow.

## Consequences

- VIDX has a fourth process, which waits without using processor time except while saving.
- The shared array, its lock and the timeout of ADR 0003 are no longer needed. The two processes of ADR 0002 and the `controller_lost` event of ADR 0003 stay.
- The requirements REQ-STA-01 to REQ-STA-05 stay valid, apart from the change to REQ-STA-03 that 004 already names. Their tests move to the new interface.
- The state machine can be tested without waiting, because tests pass the time in.
- The pipe is limited. With 64 KiB it held 2720 records of 20 bytes, about 11 s of constant change at 250 reports per second. If it is full, the input process waits, Linux drops events and reports that, and the next record says so. Until the loop reads again, a controller loss can also go unnoticed. VIDX ends after 5 s without a transmission anyway (REQ-OUT-03).
- Lost events (LOP-35) become visible to the control. What the lamp does then is defined in the new requirements REQ-WPT-17 and REQ-WPT-18, proposed together with this record: a few losses are not visible, repeated ones stop the lamp.
- The times come from the kernel, so a press keeps its real time even if the input process reads it late. By default these time stamps follow the system time and can jump. The input process therefore first switches the device to the monotonic clock (`EVIOCSCLOCKID`). The simulated controller for the SIL tests has to support this.
- If the storage hangs while VIDX has to end, the saving process can remain. 004 names this as an exception to REQ-OUT-05, to be approved together with this record.

Tried on Linux with Python 3.13: in 300 runs the writing process was killed at a random moment. All 1.86 million records arrived whole and in order, and the reader never waited.
