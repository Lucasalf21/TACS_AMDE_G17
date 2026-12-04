# Review: M1 (end controller) against SPEC.md §3.3, after S2

- **Skill:** `review-state-machine`
- **Code reviewed:** `step` in `src/tunnel/end_controller.py`, working tree on branch `rui` after S2 (parent commit: the S2 commit's parent)
- **Diagram:** SPEC.md §3.3, Figure 5 (M1, T1–T11)
- **Previous review:** `2026-12-04_M1_end-controller.md` (S1: T1, T3, T6, T10)
- **Reviewer (agent):** Claude Code, Claude Opus 5.5; **checked by:** _(group member)_

## Change since the previous review

T4 and T5 were added for S2. The S1 transitions (T1, T3, T6, T10) are unchanged.

## Transitions

| Id | Source, message [guard] | Diagram: outputs (in order) → next state | Code | Result |
|---|---|---|---|---|
| T1 | Idle, CarWaiting | `waiting = 1`, Request → Requesting | `case IDLE, CAR_WAITING` | OK (unchanged) |
| T2 | Requesting, CarWaiting | `waiting += 1` → Requesting | — | not yet (S4) |
| T3 | Requesting, Granted | Light(Green) → Green | `case REQUESTING, GRANTED` | OK (unchanged) |
| T4 | Green, CarWaiting | `waiting += 1`, no output → Green | `case GREEN, CAR_WAITING` | **OK (new)** |
| T5 | Green, Entered [waiting > 1] | `waiting -= 1`, CarIn → Green | `case GREEN, ENTERED if waiting > 1` | **OK (new)** |
| T6 | Green, Entered [waiting = 1] | `waiting = 0`, CarIn, Light(Red), Released → Idle | `case GREEN, ENTERED if waiting == 1` | OK (unchanged) |
| T7 | Green, Revoke | Light(Red), Released, Request → Requesting | — | not yet (S4) |
| T8 | Idle, Entered | Violation → Idle | — | not yet (S9) |
| T9 | Requesting, Entered | Violation → Requesting | — | not yet (S7) |
| T10 | Idle, Requesting, Green; Exited | CarOut, no change of state | `case IDLE \| REQUESTING \| GREEN, EXITED` | OK (unchanged) |
| T11 | Operating, AllRed | Light(Red) → Alarm | — | not yet (S6) |

The guards of T5 (`waiting > 1`) and T6 (`waiting == 1`) don't overlap, so the order of
the two cases doesn't matter. Green with Entered and `waiting = 0` would break the
invariant, and it falls into the ignore branch.

## Code branches not in the diagram

None.

## Ignored messages per state

Green no longer ignores CarWaiting (T4) or Entered with `waiting > 1` (T5). The rest is
as in the previous review: Granted in Idle and Green, and Revoke in Idle and Requesting,
are ignored by design (D5); the ignore branch still also covers T2, T7, T8, T9 and T11
until their scenarios exist.

## Purity (D4)

There is still no I/O, clock, logging or shared state. **OK.**

## Note

`step` now has 7 `return`s, which exceeds ruff's PLR0911 limit of 6. The rule is silenced
on this function only (`# noqa: PLR0911`): one `case` and one `return` per transition is
what keeps the function reviewable against Figure 5.

## Verdict

**Conforms for T1, T3, T4, T5, T6 and T10.** Still to implement: T2, T7, T8, T9, T11.
Recommendation R1 of the previous review (explicit per-state ignores) still stands.
