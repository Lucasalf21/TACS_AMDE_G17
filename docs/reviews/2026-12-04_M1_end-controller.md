# Review: M1 (end controller) against SPEC.md §3.3

- **Skill:** `review-state-machine`
- **Commit reviewed:** `1df325a` (branch `rui`, after S1)
- **Code:** `step` in `src/tunnel/end_controller.py` (lines 43–62), message types in `src/tunnel/messages.py`
- **Diagram:** SPEC.md §3.3, Figure 5 (M1, T1–T11) and its "Ignored messages" list
- **Reviewer (agent):** Claude Code, Claude Opus 5.5; **checked by:** _(group member)_

## Scope

Only S1's transitions are implemented so far (T1, T3, T6, T10). The other transitions
are planned for later scenarios (TEST.md §2), so they are marked **not yet** below
instead of being counted as differences. They still matter, because for now every one
of them ends up in the ignore branch (see "Temporary gaps").

## Transitions

| Id | Source, message [guard] | Diagram: outputs (in order) → next state | Code | Result |
|---|---|---|---|---|
| T1 | Idle, CarWaiting | `waiting = 1`, Request → Requesting | l. 46–48 | OK |
| T2 | Requesting, CarWaiting | `waiting += 1` → Requesting | — | not yet (S4) |
| T3 | Requesting, Granted | Light(Green) → Green (`waiting` unchanged) | l. 49–51 | OK |
| T4 | Green, CarWaiting | `waiting += 1` → Green | — | not yet (S2) |
| T5 | Green, Entered [waiting > 1] | `waiting -= 1`, CarIn → Green | — | not yet (S2) |
| T6 | Green, Entered [waiting = 1] | `waiting = 0`, CarIn, Light(Red), Released → Idle | l. 52–55 | OK (same output order) |
| T7 | Green, Revoke | Light(Red), Released, Request → Requesting | — | not yet (S4) |
| T8 | Idle, Entered | Violation → Idle | — | not yet (S9) |
| T9 | Requesting, Entered | Violation → Requesting | — | not yet (S7) |
| T10 | Operating (Idle, Requesting, Green), Exited | CarOut, no change of state | l. 56–58 | OK (not in Alarm, as in the diagram) |
| T11 | Operating, AllRed | Light(Red) → Alarm | — | not yet (S6) |

## Code branches not in the diagram

None. The four explicit cases are T1, T3, T6 and T10. The final `case _` (l. 59–62) is
the ignore branch of D5.

## Ignored messages per state

The inputs of M1 are `EndInput = Sensor | LaneCommand`: CarWaiting, Entered, Exited,
Granted, Revoke, AllRed.

| State | Ignored by design (SPEC M1 "Ignored messages") | Code | Also ignored for now (transition not yet implemented) |
|---|---|---|---|
| Idle | Granted, Revoke | `case _`: no output, same state. OK | Entered (T8), AllRed (T11) |
| Requesting | Revoke | `case _`. OK | CarWaiting (T2), Entered (T9), AllRed (T11) |
| Green | Granted | `case _`. OK | CarWaiting (T4), Entered [waiting > 1] (T5), Revoke (T7), AllRed (T11) |
| Alarm | everything | `case _`. OK (unreachable until T11) | — |

Messages that can arrive in normal operation and are ignored by design:
- **Revoke in Idle or Requesting.** The end released on its own (T6) just as the
  coordinator sent Revoke. This is ignored correctly.
- **Green with Entered and `waiting = 0`.** This would break the invariant (`waiting ≥ 1` in
  Green), and it falls into `case _`. It can't happen while the invariant holds.

## Purity (D4)

`step` builds new frozen `EndState`s and returns a list of actions. It does no I/O, reads
no clock, does no logging and touches no shared state. **OK.** The logging and sending are
in `EndController.run`, as D9 requires (`In` for `Sensor` only, then every output as `Out`,
then the sends).

## Temporary gaps (not differences, but hazards until they are implemented)

1. **Entered on red is ignored silently** (T8, T9). Until S7/S9, a red-light runner gives
   no `Violation` and no alarm: **P6 is not enforced yet**.
2. **AllRed is ignored** (T11), so the end never latches the alarm: **P7 depends on it**.
3. **Revoke in Green is ignored** (T7), so MAX_GREEN can't take the lane back: **P3/P4
   depend on it**.

No current scenario reaches these cases. TEST.md §2 orders the scenarios so that each gap
is closed by the scenario that first needs it.

## Verdict

**Conforms for the transitions implemented (T1, T3, T6, T10)**, with the right guards,
output order and next states. The ignored messages of the diagram are ignored. The
remaining transitions (T2, T4, T5, T7, T8, T9, T11) are still to be implemented.

## Recommendation (for the group to decide; the code was not changed)

- **R1.** The single `case _` currently mixes two things: messages ignored **by design** (D5)
  and transitions **not implemented yet**. AGENTS.md asks for "an explicit ignored branch,
  never a silent fall-through". When the last M1 transition lands (S9), replace `case _`
  with explicit per-state cases for the D5 messages (Granted in Idle/Green, Revoke in
  Idle/Requesting, anything in Alarm), and end with an exhaustive check. That way a future
  review can tell a sneak path from a missing transition.
