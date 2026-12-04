# Review: M2 (lane coordinator) against SPEC.md §3.3

- **Skill:** `review-state-machine`
- **Commit reviewed:** `1df325a` (branch `rui`, after S1)
- **Code:** `step` and `_empty` in `src/tunnel/lane_coordinator.py` (lines 53–83), message types in `src/tunnel/messages.py`
- **Diagram:** SPEC.md §3.3, Figure 6 (M2, T12–T26), its notes and its "Ignored messages" list
- **Reviewer (agent):** Claude Code, Claude Opus 5.5; **checked by:** _(group member)_

## Scope

Only S1's transitions are implemented so far (T12, T13, T17, T20, T22). The other
transitions are planned for later scenarios (TEST.md §2), so they are marked **not yet**
below instead of being counted as differences.

## Transitions

| Id | Source, message [guard] | Diagram: outputs (in order) → next state | Code | Result |
|---|---|---|---|---|
| T12 | Free, Request(d) | `holder = d`, Granted(d) → Held | l. 57–59 | OK |
| T13 | Held, CarIn(d) [d = holder] | `n += 1`, StartTimer(Cross, CROSS_TIMEOUT) → Held | l. 60–62 | OK (duration taken from `times`, SPEC §3.4) |
| T14 | Held, CarOut(d) [d ≠ holder, n > 0] | `n -= 1`, StopTimer(Cross) → Held | — | not yet (S4) |
| T15 | Held, Request(d) [d ≠ holder, queue empty] | `queue = [d]`, StartTimer(MaxGreen) → Held | — | not yet (S4) |
| T16 | Held, Timeout(MaxGreen) | Revoke(holder) → Held | — | not yet (S4) |
| T17 | Held, Released(d) [d = holder, n > 0] | StopTimer(MaxGreen), `holder = none` → Draining | l. 63–68 | OK (queue kept, as the diagram requires) |
| T18 | Held, Released(d) [d = holder, n = 0] | StopTimer(MaxGreen), `holder = none` → `empty` | — | not yet (S8) |
| T19 | Draining, CarOut(d) [n > 1] | `n -= 1`, StopTimer(Cross) → Draining | — | not yet (S2) |
| T20 | Draining, CarOut(d) [n = 1] | `n = 0`, StopTimer(Cross) → `empty` | l. 69–72 | OK (StopTimer(Cross) comes before the outputs of `empty`, as in the diagram) |
| T21 | Draining, Request(d) [d not in queue] | append d → Draining | — | not yet (S3) |
| T22 | `empty` [queue empty] | → Free | l. 79–83 | OK (`LaneState(FREE)`: no holder, `n = 0`, empty queue) |
| T23 | `empty` [queue = d] | `holder = d`, `queue = []`, Granted(d) → Held | — | not yet (S3); guarded by `assert` (l. 82) |
| T24 | `empty` [queue = d, e] | `holder = d`, `queue = [e]`, Granted(d), StartTimer(MaxGreen) → Held | — | not yet (S4); guarded by `assert` |
| T25 | Operating, Timeout(Cross) | StopTimer(MaxGreen), AllRed(W), AllRed(E), Alarm → Alarm | — | not yet (S6) |
| T26 | Operating, Violation(d) | StopTimer(Cross), StopTimer(MaxGreen), AllRed(W), AllRed(E), Alarm → Alarm | — | not yet (S7) |

## Code branches not in the diagram

- **`assert not state.queue` in `_empty` (l. 82).** This isn't a transition. It stands in
  for T23/T24 and fails loudly if the queue is ever non-empty. Today that can't happen,
  because only T15 and T21 add to the queue and neither is implemented. It's acceptable as
  a temporary guard, but note that Python drops `assert` under `-O`. It should go away when
  T23 is implemented (S3).

There are no other branches. The final `case _` (l. 73–76) is the ignore branch of D5.

## Ignored messages per state

The inputs of M2 are `LaneInput = FromEnd(d, Request | Released | CarIn | CarOut | Violation) | Timeout(Cross | MaxGreen)`.

| State | Ignored by design (SPEC M2 "Ignored messages") | Code | Also ignored for now (transition not yet implemented) |
|---|---|---|---|
| Free | Released (no holder), CarIn, CarOut (`n = 0`, ghost exit), Timeout(MaxGreen) | `case _`. OK | Violation (T26), Timeout(Cross) (T25; can't fire with `n = 0`) |
| Held | Request from the holder or from an end already queued, Released from a non-holder, CarIn from a non-holder, CarOut with `n = 0` | `case _`. OK | CarOut [d ≠ holder, n > 0] (T14), Request from the other end (T15), Timeout(MaxGreen) (T16), Released [n = 0] (T18), Violation (T26), Timeout(Cross) (T25) |
| Draining | CarIn, Released (no holder), Request from an end already in the queue, Timeout(MaxGreen) | `case _`. OK | CarOut [n > 1] (T19), Request [d not in queue] (T21), Violation (T26), Timeout(Cross) (T25) |
| Alarm | everything | `case _`. OK (unreachable until T25/T26) | — |

Messages that can arrive in normal operation and are ignored by design:
- **CarOut with `n = 0`.** This is a ghost exit, excluded in SPEC §2.4. It's ignored correctly
  in Free and Held. The count never goes negative, because there is no decrement without
  a guard.
- **Timeout(MaxGreen) after the timer was stopped.** This can't happen: `_stop_timer` clears
  the deadline in the same thread before the next `_expired()`, so a stopped timer never fires.

## Purity (D4)

`step` and `_empty` build new frozen `LaneState`s with `replace` and return a list of
actions. They do no I/O, read no clock and do no logging. `times` is a constant argument
(SPEC §3.4). **OK.** The timers and the logging are in `LaneCoordinator`.

## Temporary gaps (not differences, but hazards until they are implemented)

1. **Request in Draining is ignored** (T21). An end that asks while the lane is draining
   stays in Requesting **for ever**. It never asks again, because M1 has no re-request.
   **P3 is broken** until T21 and T23 exist. S3 will hit this first.
2. **CarOut with `n > 1` in Draining is ignored** (T19). The count stays above 0, so the lane
   is never granted again. The cross deadline also isn't removed, which would cause a false
   alarm once T25 exists. S2 will hit this first.
3. **Released with `n = 0` is ignored** (T18). The lane would stay held by a red end:
   deadlock. This is only reachable after Revoke (T7, T16).
4. **Timeout(Cross) and Violation are ignored** (T25, T26). The thread logs
   `LaneIn(Timeout(Cross))` and then nothing happens: **P5 and P6 aren't enforced yet**.
5. **`LaneAction` has no `Alarm` action** (`messages.py` l. 127: `ToEnd | StartTimer |
   StopTimer`). Table 4 has `LaneOut(Alarm)` to the siren, so T25/T26 will need a new
   action type and a siren inbox.

## Verdict

**Conforms for the transitions implemented (T12, T13, T17, T20, T22)**, with the right
guards, output order and next states. The ignored messages of the diagram are ignored.
The remaining transitions (T14–T16, T18, T19, T21, T23–T26) are still to be implemented.

## Recommendations (for the group to decide; the code was not changed)

- **R1.** As in the M1 review, the single `case _` mixes D5 messages with transitions that
  aren't implemented yet. When the last transition lands, replace it with explicit
  per-state ignore cases, so that a later review can tell a sneak path from a gap.
- **R2.** Replace the `assert` in `_empty` with T23/T24 in S3. Don't leave it as the only
  guard.
- **R3.** Add the `Alarm` action (and the siren's inbox in `system.start`) together with
  T25, in S6.
