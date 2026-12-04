# Review: M2 (lane coordinator) against SPEC.md §3.3, after the T25 change (S6, S11)

- **Skill:** `review-state-machine`
- **Code reviewed:** `step` in `src/tunnel/lane_coordinator.py`, and `ClearTimer` in `messages.py`, working tree on branch `rui` (parent commit `82909ed`)
- **Diagram:** SPEC.md §3.3, Figure 6 (M2), as changed: T25 and T26 now start with `ClearTimer(Cross)`
- **Previous review:** `2026-12-04_M2_lane-coordinator_S4-S6.md` (it found the timer gap this change closes)
- **Reviewer (agent):** Claude Code, Claude Opus 5.5; **checked by:** _(group member)_

## Change since the previous review

T25's outputs gained `ClearTimer(Cross)`, first, as the new Figure 6 says. A new action
type `ClearTimer` (Table 4: `LaneOut(ClearTimer(Cross))`) was added, and the thread
removes every cross deadline when it receives it.

## Transitions

| Id | Source, message [guard] | Diagram: outputs (in order) → next state | Code | Result |
|---|---|---|---|---|
| T12–T17, T19–T24 | — | as in the previous review | unchanged | OK |
| T25 | Operating, Timeout(Cross) | ClearTimer(Cross), StopTimer(MaxGreen), AllRed(W), AllRed(E), Alarm → Alarm | `case FREE \| HELD \| DRAINING, Timeout(CROSS)` | **OK (changed)**. Same outputs, in the same order |
| T18, T26 | — | — | — | not yet (S8, S7). T26 must start with `ClearTimer(Cross)` too |

## The timer gap of the previous review

It is closed for T25. S11 shows it: before the change, the actual log had a second
`LaneIn(Timeout(Cross))` at 24066 ms, for car 2's deadline, in Alarm. Now there is
none (10/10 runs). After T25 no timer is pending: `ClearTimer(Cross)` empties the cross
deadlines and `StopTimer(MaxGreen)` stops the green timer. That satisfies AGENTS.md
("timers left running when their state is left", now worded for the cross timer).

## Purity (D4)

There is still no I/O, clock, logging or shared state. **OK.** Clearing the deadlines
happens in the thread, as an action the decision function returns.

## Verdict

**Conforms for T12–T17, T19–T25.** Still to implement: T18 (S8), and T26 (S7) with
`ClearTimer(Cross)` as its first output. R1 still stands.
