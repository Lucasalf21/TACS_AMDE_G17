# Review: M2 (lane coordinator) against SPEC.md §3.3, after S2

- **Skill:** `review-state-machine`
- **Code reviewed:** `step` and `_empty` in `src/tunnel/lane_coordinator.py`, working tree on branch `rui` after S2
- **Diagram:** SPEC.md §3.3, Figure 6 (M2, T12–T26)
- **Previous review:** `2026-12-04_M2_lane-coordinator.md` (S1: T12, T13, T17, T20, T22)
- **Reviewer (agent):** Claude Code, Claude Opus 5.5; **checked by:** _(group member)_

## Change since the previous review

T19 was added for S2. The S1 transitions are unchanged.

## Transitions

| Id | Source, message [guard] | Diagram: outputs (in order) → next state | Code | Result |
|---|---|---|---|---|
| T12 | Free, Request(d) | `holder = d`, Granted(d) → Held | `case FREE, REQUEST` | OK (unchanged) |
| T13 | Held, CarIn(d) [d = holder] | `n += 1`, StartTimer(Cross, CROSS_TIMEOUT) → Held | `case HELD, CAR_IN if d == holder` | OK (unchanged) |
| T14–T16 | Held | — | — | not yet (S4) |
| T17 | Held, Released(d) [d = holder, n > 0] | StopTimer(MaxGreen), `holder = none` → Draining | `case HELD, RELEASED if …` | OK (unchanged) |
| T18 | Held, Released(d) [d = holder, n = 0] | — | — | not yet (S8) |
| T19 | Draining, CarOut(d) [n > 1] | `n -= 1`, StopTimer(Cross) → Draining | `case DRAINING, CAR_OUT if n > 1` | **OK (new)**: no guard on `d`, as in the diagram |
| T20 | Draining, CarOut(d) [n = 1] | `n = 0`, StopTimer(Cross) → `empty` | `case DRAINING, CAR_OUT if n == 1` | OK (unchanged) |
| T21 | Draining, Request(d) [d not in queue] | — | — | not yet (S3) |
| T22 | `empty` [queue empty] | → Free | `_empty` | OK (unchanged) |
| T23–T26 | — | — | — | not yet (S3, S4, S6, S7) |

The guards of T19 (`n > 1`) and T20 (`n == 1`) don't overlap. In Draining, `n > 0`
always holds, so every CarOut in Draining now has a transition.

## Code branches not in the diagram

There are none new. The `assert` in `_empty` (stand-in for T23/T24) is still there; see R2
of the previous review.

## Ignored messages per state

Draining no longer ignores CarOut with `n > 1` (T19). The rest is as in the previous
review.

## Purity (D4)

There is still no I/O, clock, logging or shared state. **OK.**

## Verdict

**Conforms for T12, T13, T17, T19, T20 and T22.** Still to implement: T14–T16, T18, T21,
T23–T26. Recommendations R1–R3 of the previous review still stand. `step` has 6 `return`s,
which is ruff's PLR0911 limit, so the next transition (S3) will need the same `noqa` as M1.
