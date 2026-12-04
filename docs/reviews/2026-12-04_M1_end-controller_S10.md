# Review: M1 (end controller) against SPEC.md §3.3, after S10

- **Skill:** `review-state-machine`
- **Code reviewed:** `step` in `src/tunnel/end_controller.py`, working tree on branch `rui` after S10 (parent commit `82909ed`)
- **Diagram:** SPEC.md §3.3, Figure 5 (M1, T1–T11)
- **Previous review:** `2026-12-04_M1_end-controller_S4-S6.md`
- **Reviewer (agent):** Claude Code, Claude Opus 5.5; **checked by:** _(group member)_

## Change since the previous review

T2 was added for S10, the scenario created because S4 does not reach T2.

## Transitions

| Id | Source, message [guard] | Diagram: outputs (in order) → next state | Code | Result |
|---|---|---|---|---|
| T1, T3–T7, T10, T11 | — | as in the previous review | unchanged | OK |
| T2 | Requesting, CarWaiting | `waiting += 1`, no output → Requesting | `case REQUESTING, CAR_WAITING` | **OK (new)**. No second `Request`: the coordinator already has this end's request |
| T8, T9 | Idle / Requesting, Entered | Violation | — | not yet (S9, S7) |

## Ignored messages per state

Requesting no longer ignores CarWaiting (T2). The rest is as in the previous review.
Without T2, the second car was not counted, so the end released the lane after the
first car (T6) and left the second waiting at a red light, with no request (seen in S10's
red step).

## Purity (D4)

There is still no I/O, clock, logging or shared state. **OK.**

## Verdict

**Conforms for T1–T7, T10, T11.** Still to implement: T8, T9 (S9, S7). R1 still stands.
