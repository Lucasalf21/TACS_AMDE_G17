# Review: M1 (end controller) against SPEC.md §3.3, after S4–S6

- **Skill:** `review-state-machine`
- **Code reviewed:** `step` in `src/tunnel/end_controller.py`, working tree on branch `rui` after S6
- **Diagram:** SPEC.md §3.3, Figure 5 (M1, T1–T11)
- **Previous review:** `2026-12-04_M1_end-controller_S2.md`
- **Reviewer (agent):** Claude Code, Claude Opus 5.5; **checked by:** _(group member)_

## Change since the previous review

T7 was added for S4, and T11 for S6. M1 did not change in S3 or S5.

## Transitions

| Id | Source, message [guard] | Diagram: outputs (in order) → next state | Code | Result |
|---|---|---|---|---|
| T1, T3, T4, T5, T6, T10 | — | as in the previous review | unchanged | OK |
| T2 | Requesting, CarWaiting | `waiting += 1` → Requesting | — | **no scenario reaches it** (S4 doesn't, see AGENT_LOG #9); still in the ignore branch |
| T7 | Green, Revoke | Light(Red), Released, Request → Requesting | `case GREEN, REVOKE` | **OK (new)**. `waiting` is kept, so the cars still at the stop line are counted for the new request |
| T8, T9 | Idle / Requesting, Entered | Violation | — | not yet (S9, S7) |
| T11 | Operating (Idle, Requesting, Green), AllRed | Light(Red) → Alarm | `case IDLE \| REQUESTING \| GREEN, ALL_RED` | **OK (new)**. AllRed in Alarm falls into the ignore branch, as the diagram requires |

## Ignored messages per state

Green no longer ignores Revoke (T7), and no Operating state ignores AllRed (T11). Alarm
ignores every message, and is now reachable. In S6, car 2's `CarWaiting` at 25000 ms is
logged as `In` and has no output.

Since Revoke now has a transition in Green, the "Revoke in Idle and Requesting" sneak path
can actually happen: the end releases on its own (T6) just as the coordinator revokes.
It is ignored, as SPEC says.

## Purity (D4)

There is still no I/O, clock, logging or shared state. **OK.**

## Verdict

**Conforms for T1, T3–T7, T10, T11.** Still to implement: T8, T9 (S7, S9). **T2 has no
scenario** (see AGENT_LOG #9), so it is not implemented: test first. R1 still stands.
