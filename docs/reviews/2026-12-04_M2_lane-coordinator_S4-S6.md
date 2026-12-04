# Review: M2 (lane coordinator) against SPEC.md §3.3, after S4–S6

- **Skill:** `review-state-machine`
- **Code reviewed:** `step` and `_empty` in `src/tunnel/lane_coordinator.py`, and the `LaneAction` type in `messages.py`, working tree on branch `rui` after S6
- **Diagram:** SPEC.md §3.3, Figure 6 (M2, T12–T26)
- **Previous review:** `2026-12-04_M2_lane-coordinator_S3.md`
- **Reviewer (agent):** Claude Code, Claude Opus 5.5; **checked by:** _(group member)_

## Change since the previous review

T14, T15, T16 and T24 were added for S4, and T25 for S6, together with the `Alarm` action
(`SirenCommand.ALARM`, Table 4: `LaneOut(Alarm)`), which closes R3. S5 needed no new
transition. `_empty` now takes `times`, for T24's `StartTimer(MaxGreen)`.

## Transitions

| Id | Source, message [guard] | Diagram: outputs (in order) → next state | Code | Result |
|---|---|---|---|---|
| T12, T13, T17, T19–T23 | — | as in the previous review | unchanged | OK |
| T14 | Held, CarOut(d) [d ≠ holder, n > 0] | `n -= 1`, StopTimer(Cross) → Held | `case HELD, CAR_OUT if d != holder and n > 0` | **OK (new)** |
| T15 | Held, Request(d) [d ≠ holder, queue empty] | `queue = [d]`, StartTimer(MaxGreen) → Held | `case HELD, REQUEST if d != holder and not queue` | **OK (new)** |
| T16 | Held, Timeout(MaxGreen) | Revoke(holder) → Held | `case HELD, Timeout(MAX_GREEN)` | **OK (new)**. An `assert` narrows `holder` for mypy; Held always has a holder |
| T18 | Held, Released [d = holder, n = 0] | — | — | not yet (S8) |
| T24 | `empty` [queue = d, e] | `holder = d`, `queue = [e]`, Granted(d), StartTimer(MaxGreen) → Held | `_empty`, `case (d, e)` | **OK (new)**. Same output order |
| T25 | Operating, Timeout(Cross) | StopTimer(MaxGreen), AllRed(W), AllRed(E), Alarm → Alarm | `case FREE \| HELD \| DRAINING, Timeout(CROSS)` | **OK (new)**. Same output order. Timeout(Cross) in Alarm is ignored |
| T26 | Operating, Violation(d) | — | — | not yet (S7) |

## Code branches not in the diagram

- **`_empty`, `case _`.** This raises `AssertionError("impossible queue")`. The queue holds
  at most both ends, without repeats (T15 and T21 guard this), so the branch is unreachable.
  It replaces the earlier `NotImplementedError` stand-in for T24.

## Ignored messages per state

- **Held:** Request from the end already queued (a second T15) is ignored, as SPEC says.
  Released, CarIn and CarOut that fail their guards are ignored as before.
- **Draining:** Timeout(MaxGreen) is ignored. It can't happen, because T17 stops the timer.
- **Alarm:** every message is ignored, now that it is reachable.

## Design gap found (SPEC, not code)

**T25 leaves the deadlines of the other cars inside running.** SPEC's note under M2 says
"T25 stops only the green timer: the cross timer has just fired", but only the *oldest*
deadline fired (D11: one deadline per car). With `n > 1` at the alarm, each remaining
deadline later fires in Alarm, is logged as `LaneIn(Timeout(Cross))`, and is ignored.
AGENTS.md forbids "timers left running when their state is left". T26 has the same gap:
`StopTimer(Cross)` removes only the oldest deadline. S6 has a single car inside, so no
scenario shows this yet. **Proposed fix, for the group to decide:** T25 and T26 stop
*every* cross deadline (e.g. one `StopTimer(Cross)` per car still inside, or a new
`StopAllTimers`), and a regression scenario with two cars inside at the alarm.

## Purity (D4)

There is still no I/O, clock, logging or shared state. **OK.**

## Verdict

**Conforms for T12–T17, T19–T25.** Still to implement: T18 (S8) and T26 (S7). R1 still
stands. R3 is done. The T25/T26 timer gap above needs a decision on the spec.
