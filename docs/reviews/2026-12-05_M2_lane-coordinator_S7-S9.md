# Review: M2 (lane coordinator) against SPEC.md §3.3, after T18 and T26 (S7, S8, S9)

- **Skill:** `review-state-machine`
- **Code reviewed:** `step`, `_alarm` and `_empty` in `src/tunnel/lane_coordinator.py`, working tree on branch `rui` (parent commit `8048fb9`)
- **Diagram:** SPEC.md §3.3, Figure 6 (M2), its notes and its list of ignored messages
- **Previous review:** `2026-12-04_M2_lane-coordinator_S11.md`
- **Reviewer (agent):** Claude Code, Claude Opus 5.5; **checked by:** _(group member)_

## Transitions

| Id | Source, message [guard] | Diagram: outputs (in order) → next state | Code | Result |
|---|---|---|---|---|
| T12–T17, T19–T24 | — | as in the previous review | unchanged | OK |
| T18 | Held, Released(d) [d = holder, n = 0] | StopTimer(MaxGreen), holder = none → `empty` | `case HELD, RELEASED if d == holder and n == 0`, then `_empty` | **OK (new)**. StopTimer comes first, then the outputs of T22/T23/T24 |
| T25 | Operating, Timeout(Cross) | ClearTimer(Cross), StopTimer(MaxGreen), AllRed(W), AllRed(E), Alarm → Alarm | same `case`; outputs now built by `_alarm()` | OK (refactored, same list in the same order) |
| T26 | Operating, Violation(d) | ClearTimer(Cross), StopTimer(MaxGreen), AllRed(W), AllRed(E), Alarm → Alarm | `case FREE \| HELD \| DRAINING, Violation`, `_alarm()` | **OK (new)**. Any sender, any substate of Operating, as the diagram draws it |

All fifteen transitions of Figure 6 are now implemented.

## Guards of `Released`

`Released` from the holder is split by `n` into T17 (`n > 0`) and T18 (`n = 0`), so the
two guards cover every case. `Released` from a non-holder, or outside Held, is ignored
(D5), as the list says.

## Ignored messages per state (D5)

Unchanged from the previous review, except `Violation`: it was ignored in every state,
and now it is T26 in Free, Held and Draining, and ignored only in Alarm. That is what the
list of ignored messages says ("every message in `Alarm`").

## Timers

After T26 no timer is pending: `ClearTimer(Cross)` and `StopTimer(MaxGreen)` (D10). S7
shows it: car 1's cross deadline (22000) would come after the Violation at 6000, and no
`LaneIn(Timeout(Cross))` appears in 10/10 runs. T18 stops MaxGreen. If the queue still
holds an end after the grant, T24 restarts it, which cannot happen after T18 in Held,
since the queue there holds at most the other end.

## Purity (D4)

No I/O, clock, logging or shared state. `_alarm` builds a list and does nothing else. **OK.**

## Verdict

**Conforms: T12–T26.** `# noqa: PLR0912` was added next to `PLR0911` (13 branches, one per
transition), for the same reason. R1 still stands.
