# Review: M2 (lane coordinator) against SPEC.md §3.3, after S3

- **Skill:** `review-state-machine`
- **Code reviewed:** `step` and `_empty` in `src/tunnel/lane_coordinator.py`, working tree on branch `rui` after S3
- **Diagram:** SPEC.md §3.3, Figure 6 (M2, T12–T26)
- **Previous review:** `2026-12-04_M2_lane-coordinator_S2.md`
- **Reviewer (agent):** Claude Code, Claude Opus 5.5; **checked by:** _(group member)_

M1 did not change in S3, so it was not reviewed again.

## Change since the previous review

T21 and T23 were added. The `assert` stand-in in `_empty` was replaced by a `match` on the
queue (R2 of the first review).

## Transitions

| Id | Source, message [guard] | Diagram: outputs (in order) → next state | Code | Result |
|---|---|---|---|---|
| T12, T13, T17, T19, T20 | — | as in the previous review | unchanged | OK |
| T14–T16, T18 | Held | — | — | not yet (S4, S8) |
| T21 | Draining, Request(d) [d not in queue] | append d to queue, no output → Draining | `case DRAINING, REQUEST if d not in queue` | **OK (new)**. The FIFO order is kept by appending at the end (D7) |
| T22 | `empty` [queue empty] | → Free | `_empty`, `case ()` | OK |
| T23 | `empty` [queue = d] | `holder = d`, `queue = []`, Granted(d) → Held | `_empty`, `case (d,)` | **OK (new)**. `n` is carried over, and it is 0 on every path into `empty` |
| T24 | `empty` [queue = d, e] | `holder = d`, `queue = [e]`, Granted(d), StartTimer(MaxGreen) → Held | `_empty`, `case _` raises `NotImplementedError` | not yet (S4) |
| T25, T26 | — | — | — | not yet (S6, S7) |

T20's outputs come before the choice's outputs: `StopTimer(Cross)`, then `Granted(d)`. This
matches the order in which the diagram reaches `empty` from T20, and it matches S3's
expected log.

## Code branches not in the diagram

- **`_empty`, `case _` (two ends queued).** This raises `NotImplementedError` until T24 is
  implemented. It can be reached already: in Draining, both ends can request, through
  T21 twice (for example, W gets a new car while E is queued). No scenario does that before
  S4. Unlike the `assert` it replaces, it isn't removed by `python -O`. It fails the thread
  loudly, which fails the test (SPEC §3.4, "Failures").

## Ignored messages per state

Draining no longer ignores a Request from an end that isn't queued (T21). A Request from an
end already in the queue is still ignored, as SPEC says. The rest is as in the previous review.

## Purity (D4)

There is still no I/O, clock, logging or shared state. **OK.**

## Note

`step` now has 7 `return`s, so it has the same `# noqa: PLR0911` as M1's `step`, for the
same reason.

## Verdict

**Conforms for T12, T13, T17, T19–T23.** Still to implement: T14–T16, T18, T24–T26.
R1 (explicit per-state ignores) and R3 (the `Alarm` action) still stand. R2 is done.
