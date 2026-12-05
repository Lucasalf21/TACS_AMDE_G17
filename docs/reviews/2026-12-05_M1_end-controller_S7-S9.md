# Review: M1 (end controller) against SPEC.md §3.3, after T8 and T9 (S7, S9)

- **Skill:** `review-state-machine`
- **Code reviewed:** `step` in `src/tunnel/end_controller.py`, working tree on branch `rui` (parent commit `8048fb9`)
- **Diagram:** SPEC.md §3.3, Figure 5 (M1), and its list of ignored messages
- **Previous review:** `2026-12-04_M1_end-controller_S10.md`
- **Reviewer (agent):** Claude Code, Claude Opus 5.5; **checked by:** _(group member)_

## Transitions

| Id | Source, message [guard] | Diagram: outputs (in order) → next state | Code | Result |
|---|---|---|---|---|
| T1–T7, T10, T11 | — | as in the previous review | unchanged | OK |
| T8 | Idle, Entered | Violation → Idle | `case IDLE, ENTERED` | **OK (new)**. `waiting` stays 0 |
| T9 | Requesting, Entered | Violation → Requesting | `case REQUESTING, ENTERED` | **OK (new)**. `waiting` is unchanged: the car that drove in is not taken off the count, which does not matter, because T26 latches the alarm next |

All eleven transitions of Figure 5 are now implemented.

## Ignored messages per state (D5)

| State | Ignored | Code |
|---|---|---|
| Idle | Granted, Revoke | `case _` |
| Requesting | Revoke | `case _` |
| Green | Granted. `Entered` with `waiting = 0` cannot occur (invariant `waiting ≥ 1` in Green; T5 and T6 cover `> 1` and `= 1`) | `case _` |
| Alarm | every message, `Entered` included (D10) | `case _` |

No branch of the code is outside the diagram. Every `Entered` now has a transition
in Operating (T5, T6, T8, T9), so a red-light runner can no longer fall into the
ignore branch: the sneak path that R1 warned about for `Entered` is closed.

## Purity (D4)

No I/O, clock, logging or shared state. **OK.**

## Verdict

**Conforms: T1–T11.** R1 (explicit per-state ignores instead of one `case _`) still stands as a recommendation.
