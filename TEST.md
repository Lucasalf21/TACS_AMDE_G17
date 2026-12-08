# Single-lane tunnel controller: test plan

> **Status: Issue #1 grant and alarm safety contract (draft).** Structure
> follows the airlock worked example's TEST.md. This draft updates the test
> plan for **Issue #1**, to be implemented in **Issue #2** (and kept separate
> from **Issue #5**). Existing `scenarios/s1–s11` expected logs are **not**
> edited here and remain at the v1 baseline until Issue #2; baseline failing
> evidence for the grant/alarm race is kept separate from this contract.
> Expected logs are **not** written here: they come from a fresh
> `derive-expected-log` session that reads only SPEC.md, TEST.md, the
> scenario inputs, and `tracecheck/README.md`, and are reviewed by us.

This plan says how the specification in [SPEC.md](SPEC.md) is verified: what
is tested, and when that is enough (sections 1 and 2), and how the tests are
built (section 3). The ids J, A, E, P, M, T and D refer to SPEC.md, and S to
the scenarios below. Each test is a scenario, run on the real threads: a text
file saying what the cars do and what goes wrong, and an expected log, the
messages the system must log, written from the specification.

## 1. Criteria

*Draft.* The tests are adequate when:

1. **Coverage.** The scenarios exercise every journey (J1–J3), every
   alternative and exception flow (A1, A2, E1, E2), and the reachable
   transitions of M1 and M2, as section 2 shows. Defensive race transitions
   (`T3a`, `T5a`, `T7a`–`T7c`, `T16a`, `T16b`) and
   M1 `T11` / ignored-input conformance are covered by planned Issue #2 unit
   and transition tests (including a stuck platoon with a pending or
   simultaneously due `MaxGreen` timer). Coverage marked for S12–S14 and
   migrated S1–S11 is **planned** until Issue #2 runs.
2. **Requirements verification.**
   - Every property (P1–P7) is challenged by at least one scenario.
   - The actual logs match the expected logs, time bounds included.
   - Expected logs are written from the specification, never from the
     program's output. When they differ, the specification decides whether
     the code or the specification is wrong.
   - The safety properties P1, P2, P6 and P7 are also checked over each whole
     log by a small function in the test, since a gap (`...`) in an expected
     log can hide a violation.
3. **Design conformance.** Each decision function (M1 in
   `end_controller.py`, M2 in `lane_coordinator.py`) is reviewed against its
   state machine (SPEC.md §3.3) with the `review-state-machine` skill:
   - every transition, with its guard, its outputs (in order) and its next state;
   - nothing more;
   - every ignored event (the sneak paths).

   The review is repeated after every change to a machine or its code, and
   each report is kept in `docs/reviews/`.
4. **Concurrency.** The race scenario S5 runs 10 times (`REPEAT=10 pytest`).
   Every run must match one of the allowed outcomes, and the test reports how
   many runs matched each one.

**Limitations.**
- Passing these tests is evidence that the tested scenarios behave
  correctly, not proof for every interleaving of the threads.
- Only these faults are simulated: a stuck car, a red-light runner (with or
  without a waiting-sensor detection), and a stalled car. Missed entry or exit
  detections in general, ghost exits, lost or duplicated messages, and faults
  in the lights or the siren are not (SPEC.md §2.4).
- A message out of protocol inside a skipped part of an expected log (`...`)
  goes unseen, unless it also breaks P1, P2, P6 or P7.
- Timing is checked to within `SLACK` = 1 s of log time (section 3.4).

## 2. Test scenarios

*Draft.* The scenarios are listed in implementation order. Times are in ms of
real (log) time, and inputs are in the format of section 3.3, with the
defaults `cross = 10500` and `headway = 2000`. "Transitions added" lists the
transitions that no earlier scenario covers.

| # | Scenario | Inputs | What must happen | Checks | Transitions added |
|---|---|---|---|---|---|
| S1 | One car, W→E, tunnel empty (main scenario, SPEC.md Figure 4) | `car 1 at 0 from w` | W green at once; car enters at 2000; W red and releases; car leaves at E at 12500; lane free | J1, P1, P2 | T1, T3, T6, T12, T13, T17, T20, T22 (v1 T10 → M2 T20; Issue #2 adds T3b, T8a, T12a) |
| S2 | Platoon W→E, cars arriving while green | `car 1 at 0 from w`, `car 2 at 1000 from w`, `car 3 at 3000 from w` | W stays green for all three (entries at 2000, 4000, 6000), releases after the third; lane free after the third exit (16500) | J2, P1, P2 | T4, T5, T19 |
| S3 | Car waits at E while a W car is inside | `car 1 at 0 from w`, `car 2 at 5000 from e` | E queued while draining; E green only after car 1 has left (12500); car 2 crosses | J3, P1, P2, P3 | T21, T23 |
| S4 | Continuous W traffic, a car waits at E | `car 1 at 0 from w`, `cars 2-22 at 1000 every 2000 from w`, `car 23 at 11500 from e` | W revoked 30 s after E's request (41500), not before; W asks again; E green after the drain, within 70 s of its request; then W again | A1, J2, J3, P1, P2, P3, P4 (both bounds) | T7, T14, T15, T16, T17c, T24 |
| S5 | Race: both ends at the same moment (run 10 times) | `car 1 at 0 from w`, `car 2 at 0 from e` | either W or E is served first (D7), the other after the drain; never both green | A2, J1, J3, P1, P2, P3 | — |
| S6 | Stuck car | `car 1 at 0 from w stuck`, `car 2 at 25000 from e` | alarm at `CROSS_TIMEOUT` after car 1 entered (22000, both bounds on timeout and modeled alarm), both red; car 2 never gets green | E1, P1, P5 (both bounds), P7 | T11, T25 |
| S7 | Red-light runner, after waiting | `car 1 at 0 from w`, `car 2 at 5000 from e runs_red 1000` | car 2 waits (E requesting), then enters on red at 6000: `Violation`, alarm, both red; nothing green afterwards | E2, P1, P6, P7 | T26 (v1 T9 → M2 T26) |
| S8 | Stalled car at the green end | `car 1 at 0 from w stall`, `car 2 at 5000 from e` | W green but car 1 never enters; W revoked at 35000 with the tunnel empty (`T18c`); E green at once; W green again after car 2 has left | A1, P1, P2, P3, P4 (both bounds) | T18c |
| S9 | Red-light runner missed by the waiting sensor | `car 1 at 0 from e sneaks` | car 1 enters at an idle red end: `Violation`, alarm, both red | E2, P1, P6, P7 | — (v1 T8 → M2 T26, added in S7) |
| S10 | Two cars wait at a red end while the lane drains | `car 1 at 0 from e`, `car 2 at 5000 from w`, `car 3 at 7000 from w` | W asks at 5000 and counts car 3 while still red; W green once car 1 has left (12500); both W cars cross under that green (entries at 14500, 16500), W releases after the second | J2, J3, P1, P2, P3 | T2 |
| S11 | Stuck car with another car behind it (regression: alarm timers) | `car 1 at 0 from w stuck`, `car 2 at 1000 from w` | both cars enter (2000, 4000); car 1 never leaves, so car 2 cannot either; alarm at 22000 (both bounds on timeout and modeled alarm); no further `Timeout(Cross)` for car 2 (its deadline is cleared) | E1, P1, P5 (both bounds), P7 | — |
| S12 | *Planned (Issue #2):* Normal grant control and handover with queued request | `car 1 at 0 from w`, `car 2 at 5000 from e`, `car 3 at 11500 from w` | W granted, sends `RequestGreen`, M2 commits `Light(W, Green)`; E and W queue while draining (`LaneIn(Request(E))` and `LaneIn(Request(W))` before `12500` exit, `1000` ms margin); on `12500` exit, E gets `Granted(E)`, sends `RequestGreen(E)`, M2 commits `Light(E, Green)` and starts `MAX_GREEN` at `Light(E, Green)` (W already queued); E applies `Red` before releasing `holder`, then W gets green after E drains (`25000`) | J3, P1, P2, P3, P4 | — (exercised via migrated S1: T3b, T8a, T12a) |
| S13 | *Planned (Issue #2):* Before-siren activation attempt during atomic shutdown | `car 1 at 0 from w`, `car 2 at 500 from e sneaks` (causal gates: `grant_ready`, `shutdown_prefix_logged`, `enqueue_confirmed`, `dequeue_confirmed`) | `W` reaches `grant_ready`; East entry causally follows `grant_ready` (`500` ms nominal); M2 pauses after `LaneOut(AllRed(E))` (outside log lock, before `LaneOut(Alarm)` and dispatch); `W` sends `Out(W, RequestGreen)` and `enqueue_confirmed` proves M2 inbox enqueue before `LaneOut(Alarm)` is logged and reds/`AllRed`/siren are dispatched; `dequeue_confirmed` proves M2 dequeues `LaneIn(RequestGreen(W))` in `Alarm` and ignores it | E2, P1, P2, P6, P7 | `RequestGreen` queued before siren, ignored in `Alarm` |
| S14 | *Planned (Issue #2):* After-siren activation attempt with outstanding `Granted(W)` | `car 1 at 0 from w`, `car 2 at 500 from e sneaks` (causal gates: `grant_ready`, `siren_enqueued`, `dequeue_confirmed`) | Same W waiter / E runner setup: `W` holds at `grant_ready` (between `Granted(W)` and `T3` output, so `AllRed(W)` cannot displace it); East entry causally follows `grant_ready`; `W` is released only on `siren_enqueued` (after all other shutdown dispatches); separate bounded observer confirms `dequeue_confirmed` (`LaneIn(RequestGreen(W))` in `Alarm`) | E2, P1, P2, P6, P7 | `RequestGreen` emitted after siren, ignored in `Alarm` |
| S15 | East granted while west is already queued, a car stalled at east (issue #3) | `car 1 at 0 from w`, `car 2 at 5000 from e stall`, `car 3 at 7000 from w` | E and W both queue while the lane drains; at 12500 E is granted with W still queued (T24); car 2 never drives in, so E stays green until revoked, `MAX_GREEN` after the later of W's request and E's own `Light(Green)`, and not before; W green, car 3 crosses; E green again after it has left. *Expected log still in the v1 protocol (`MAX_GREEN` started by T24 with the grant); migrated with S1–S11 in Issue #2* | A1, J3, P1, P2, P3, P4 (both bounds, from E's green) | — |

Across S1–S15, all reachable baseline transitions (with retired v1 `T8`–`T10`
mapped to M2 `T26` and `T14`/`T19`/`T20`) and Issue #1 deltas `T3b`, `T8a`,
`T8b`, `T12a`, `T17c`, and `T18c` are covered when Issue #2 runs. Defensive
transitions (`T3a`, `T5a`, `T7a`–`T7c`, `T16b` unreachable under the two-end
invariant, `T18`), interleaving-dependent `T16a`, and conditional paths
(`T12b` vs `T15` in S5/S8, `T21` in S5) are covered by Issue #2 unit and
transition tests. Planned scenario inputs S12–S14 live below in documentation
until Issue #2 so `pytest` collection is not affected.

#### Planned scenario inputs and scheduling descriptions (Issue #2)

These blocks are self-contained inputs for the `derive-expected-log` oracle
(together with `SPEC.md`, `TEST.md`, and `tracecheck/README.md`).

- **S12 (`s12_grant_control.txt`):**
  ```text
  # S12: normal grant control and handover with queued request (J3, P1, P2, P3, P4; Issue #2)
  car 1 at 0 from w
  car 2 at 5000 from e
  car 3 at 11500 from w
  ```
  *Timing anchors and causal requirements (log ms):* `car 1` arrives `0`,
  enters `2000`, exits `12500` (**`1000` ms** after `car 3` arrives at `11500`,
  `2 × ORDER_MARGIN`). Both `LaneIn(Request(E))` and `LaneIn(Request(W))`
  must be observed by M2 in `Draining` before `12500` exit (proving FIFO
  queueing ahead of `12500`, rather than sender `Out(Request)` alone).
  `car 2` receives `Granted(E)` at `12500`, sends `RequestGreen(E)`, and
  `LaneIn(RequestGreen(E))` → `LaneOut(Light(E, Green))` +
  `LaneOut(StartTimer(MaxGreen, 30000))` occur at `12500`; anchor P4
  `within 30000` at `LaneOut(Light(E, Green))` (when `W` is already queued in
  M2). `car 2` enters `14500` (`T17` red-before-holder-release holds by
  transition invariant), exits `25000`; `car 3` receives `Granted(W)` →
  `LaneOut(Light(W, Green))` at `25000`, enters `27000`, exits `37500`.
  - *P3 oracle anchors and scenario-only regression budget:* The executable
    S12 `tracecheck` oracle explicitly checks `within 70000` (`# P3: WAIT_LIMIT`)
    from each sender `Out(d, Request)` to M2's committed `LaneOut(Light(d, Green))`:
    1. `Out(W, Request)` (`0` ms) → `LaneOut(Light(W, Green))` (`0` ms) `within 70000` (`70 000` ms headroom);
    2. `Out(E, Request)` (`5000` ms) → `LaneOut(Light(E, Green))` (`12500` ms) `within 70000` (`7 500` ms nominal, `62 500` ms headroom);
    3. `Out(W, Request)` (`11500` ms) → `LaneOut(Light(W, Green))` (`25000` ms) `within 70000` (`13 500` ms nominal, `56 500` ms headroom).
    Because S12 uses nominal crossings (`cross = 10500` ms) and early
    releases, `70 000` ms acts as a **scenario-only regression budget** with
    ample headroom; the generalized end-to-end contract when drains and
    `MAX_GREEN` hit their full `70 s` logical limit is `WAIT_LIMIT + RUNTIME_BUDGET`
    (SPEC §2.2), where `RUNTIME_BUDGET` is validated separately per runtime
    environment and not proved by `SLACK = 1000` ms.

- **S13 (`s13_before_siren_attempt.txt`):**
  ```text
  # S13: before-siren activation attempt during atomic shutdown (E2, P1, P2, P6, P7; Issue #2)
  # Causal gates (bounded failure path on every gate, no assumed wall times):
  #   1. grant_ready: hold W after receiving Granted(W) before sending Out(W, RequestGreen);
  #      East entry (500 ms nominal) causally starts only after grant_ready.
  #   2. shutdown_prefix_logged: pause M2 after LaneOut(AllRed(E)) is logged (outside log lock,
  #      before LaneOut(Alarm) is logged and before dispatch), keeping M2 from processing inputs.
  #   3. enqueue_confirmed: release W to send Out(W, RequestGreen) and wait for successful enqueue
  #      into C's inbox; then resume M2 to log LaneOut(Alarm), then dispatch Light(Red), AllRed, and Alarm.
  #   4. dequeue_confirmed: separate bounded observer confirms C dequeues LaneIn(RequestGreen(W)) in Alarm.
  #   5. Runner exit Exited(W) is gated after dequeue_confirmed (or allowed interleavings enumerated).
  car 1 at 0 from w
  car 2 at 500 from e sneaks
  ```
  *Scheduling and proof:* `car 1` arrives at `0` (`In(W, CarWaiting)` →
  `Out(W, Request)` → `LaneIn(Request(W))` → `LaneOut(Granted(W))`), and `W`
  pauses at `grant_ready`. Only after `grant_ready`, `car 2` sneaks at `E`
  (`500` ms nominal) and `hwE` sends `Entered(E, unreported)` to `C`. `C`
  enters `T26`, logs `LaneIn(Entered(E, unreported))` through
  `LaneOut(AllRed(E))`, and pauses at `shutdown_prefix_logged` (outside the
  log lock, before `LaneOut(Alarm)` and before dispatch). `W` is released to
  emit `Out(W, RequestGreen)`, and `enqueue_confirmed` asserts successful
  enqueue into `C`'s inbox. `C` then logs `LaneOut(Alarm)` and dispatches
  `Light(Red)`, `AllRed`, and `Alarm`. Finally, `dequeue_confirmed`
  (observed by a separate bounded observer) confirms `C` dequeues
  `LaneIn(RequestGreen(W))` in `Alarm` with no activation outputs. Every gate
  has a bounded timeout that fails the run loudly.

- **S14 (`s14_after_siren_attempt.txt`):**
  ```text
  # S14: after-siren activation attempt with outstanding Granted(W) (E2, P1, P2, P6, P7; Issue #2)
  # Causal gates (bounded failure path on every gate, no assumed wall times):
  #   1. grant_ready: hold W between Granted(W) receipt and T3 Out(W, RequestGreen) so AllRed(W)
  #      cannot displace the outstanding attempt; East entry (500 ms nominal) starts after grant_ready.
  #   2. siren_enqueued: release W only upon observing successful Alarm enqueue to siren after
  #      all other T26 shutdown dispatches (Light(Red), AllRed).
  #   3. dequeue_confirmed: separate bounded observer (outside M2) confirms C dequeues
  #      LaneIn(RequestGreen(W)) in Alarm with no activation outputs.
  #   4. Runner exit Exited(W) is gated after dequeue_confirmed (or allowed interleavings enumerated).
  car 1 at 0 from w
  car 2 at 500 from e sneaks
  ```
  *Scheduling and proof:* Same W waiter / E runner setup as S13. `W` retains
  outstanding `Granted(W)` at `grant_ready` while `car 2` sneaks at `E`
  (`500` ms nominal) and triggers `T26` (`LaneIn(Entered(E, unreported))` →
  `LaneOut(Violation(E))` → … → `LaneOut(Alarm)`). Only after
  `siren_enqueued` confirms `Alarm` is enqueued to `siren` (after `Light(Red)`
  and `AllRed` dispatches) does `W` emit `Out(W, RequestGreen)` (before
  processing `AllRed(W)`). A separate bounded observer confirms
  `dequeue_confirmed` (`LaneIn(RequestGreen(W))` in `Alarm`), proving M2
  receipt and rejection without deadlocking M2. Every gate has a bounded
  failure path.

- **S10** was added when deriving S4's expected log showed that S4 never
  reaches T2: its last west car arrives at 41000, before W asks again at 41500.
- **S11** is a regression scenario for a gap found in the review of T25: with
  more than one car inside, the alarm must stop every cross deadline, not only
  the one that fired (SPEC §3.3, notes on M2).
- **S15** was added for issue #3 (first numbered S12, renumbered because
  S12–S14 are Issue #2's): in S4 and S8 the `MAX_GREEN` timer starts at the
  other end's request, after the green end's `Light(Green)`, and in S4 the
  second green end releases early. Only T24 grants an end while the other is
  already queued, so only here does P4's lower bound count from the green
  end's own `Light(Green)`. Deriving its expected log showed that the v1 T24
  started the timer with the grant, before that green; the Issue #1 contract
  now starts it at applied green (D14, `T12a`). tracecheck's `after` has no
  tolerance, so the test sees any gap.

### Traceability matrix

*Draft.* An X means the scenario exercises the item. For properties, it means
the scenario challenges the property and the test checks it on the log
(P1, P2, P6 and P7 are also checked over every whole log).

| Item | S1 | S2 | S3 | S4 | S5 | S6 | S7 | S8 | S9 | S10 | S11 | S12 | S13 | S14 | S15 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| J1 | X | | | | X | | | | | | | | | | |
| J2 | | X | | X | | | | | | X | | | | | |
| J3 | | | X | X | X | | | | | X | | X | | | X |
| A1 | | | | X | | | | X | | | | | | | X |
| A2 | | | | | X | | | | | | | | | | |
| E1 | | | | | | X | | | | | X | | | | |
| E2 | | | | | | | X | | X | | | | X | X | |
| P1 | | | X | X | X | | | X | | X | | X | X | X | X |
| P2 | X | X | X | X | X | | | X | | X | | X | X | X | X |
| P3 | | | X | X | X | | | X | | X | | X | | | X |
| P4 | | | | X | | | | X | | | | X | | | X |
| P5 | | | | | | X | | | | | X | | | | |
| P6 | | | | | | | X | | X | | | | X | X | |
| P7 | | | | | | X | X | | X | | X | | X | X | |
| T1 | X | X | X | X | X | X | X | X | | X | X | X | X | X | X |
| T2 | | | | | | | | | | X | | | | | |
| T3 | X | X | X | X | X | X | X | X | | X | X | X | X | X | X |
| T3a | | | | | | | | | | | | | | | |
| T3b | X | X | X | X | X | X | X | X | | X | X | X | | | X |
| T4 | | X | | X | | | | | | | X | | | | |
| T5 | | X | | X | | | | | | X | X | | | | |
| T6 | X | X | X | X | X | X | X | X | | X | | X | | | X |
| T7 | | | | X | | | | X | | | | | | | X |
| T7a–c | | | | | | | | | | | | | | | |
| T8a | X | X | X | X | X | X | X | X | | X | | X | | | X |
| T8b | | | | X | | | | X | | | | | | | X |
| T11 | | | | | | X | X | | X | | X | | X | X | |
| T12 | X | X | X | X | X | X | X | X | | X | X | X | X | X | X |
| T12a | X | X | X | X | X | X | X | X | | X | X | X | | | X |
| T12b | | | | | C | | | C | | | | | | | C |
| T13 | X | X | X | X | X | X | X | X | | X | X | X | | | X |
| T14 | | | | X | | | | | | | | | | | |
| T15 | | | | X | C | | | C | | | | | | | C |
| T16 | | | | X | | | | X | | | | | | | X |
| T16a | | | | C | | | | | | | | | | | |
| T16b | | | | | | | | | | | | | | | |
| T17 | X | X | X | X | X | X | X | X | | X | | X | | | X |
| T17c | | | | X | | | | | | | | | | | |
| T18 | | | | | | | | | | | | | | | |
| T18c | | | | | | | | X | | | | | | | X |
| T19 | | X | | X | | | | | | X | | | | | |
| T20 | X | X | X | X | X | | | X | | X | | X | | | X |
| T21 | | | X | X | C | | X | | | X | | X | | | X |
| T22 | X | X | X | X | X | | | | | X | | X | | | |
| T23 | | | X | X | X | | | X | | X | | X | | | X |
| T24 | | | | X | | | | | | | | X | | | X |
| T25 | | | | | | X | | | | | X | | | | |
| T26 | | | | | | | X | | X | | | | X | X | |

> **Migration & coverage notes (Issue #1 → Issue #2):**
> - *Planned status:* Coverage for S12–S14 and migrated S1–S11 is **planned**
>   until Issue #2 implements the new contract; existing S1–S11 expected logs
>   are not modified here.
> - *Retired v1 transitions:* v1 `T8` (S9) and `T9` (S7) moved to M2 `T26`;
>   v1 `T10` (S1–S5, S8, S10) moved to M2 `T14`/`T19`/`T20`.
> - *Conditional (`C`) vs. defensive / untested:* `S5` and `S8` exercise `T12b`
>   if the competing `Request` reaches M2 before current-holder activation
>   (`T12a`), or `T15` if it arrives after; `S5` can also reach `T21` if the
>   competing request arrives during `Draining`. `S4` exercises `T16a` if an exit
>   arrives while `Held.Closing` (interleaving-dependent). `T16b` is
>   **defensive / unreachable** under the two-end invariant (at `T16` expiry the
>   only other end is already in `queue`, and nothing removes it while closing)
>   and is not claimed as exercised. `T3a`, `T5a`, `T7a`–`T7c`, `T16b`, `T18`
>   (normal `T6` release delayed until after drain), and M1 `T11` / ignored-input
>   conformance (since `LaneOut(AllRed)` alone does not prove M1 processed `T11`)
>   are covered by planned Issue #2 unit and transition tests.
> - *Checked on every log vs. challenged:* `P1`, `P2`, `P6`, and `P7` are
>   checked over **every whole log** by `log_checks.py`; an `X` in the matrix
>   marks scenarios that specifically **challenge** that property (in particular,
>   S13 and S14 challenge `P2` by attempting activation with the violating car
>   observed inside; for `P1`, only scenarios with both ends in contention —
>   S3–S5, S8, S10, S12–S14 — challenge mutual exclusion). `T3b`, `T8a`, and
>   `T12a` are first exercised by migrated `S1`, not added by `S12`. `S11`
>   exercises `T5` for both entries and has no `T6`/`T17` release or `T19` exit.
>   `S6` and `S7` exercise `T8a` on the first West car's normal release before
>   the fault. `S8` exercises `T18c` (closing release with `n = 0`), not `T18`.
> - *S15:* its column was mapped from its v1 column as S8's was (v1 `T10`
>   retired, v1 `T18` → `T18c`, the revoke → `T8b`; `T12b`/`T15` conditional on
>   whether E's new request reaches M2 before W's applied green). Planned, like
>   S1–S11, until its expected log is migrated in Issue #2.

> The rows for S4, S5 and S8 were worked out by hand from M1 and M2. The
> `derive-expected-log` session must confirm them, citing the transition
> behind each line of the expected log; correct this matrix if it disagrees.
>
> Some scenarios challenge a property only weakly. In S1, S2 and S9 only one
> end is ever active, so P1 and P2 are checked on the log, but nothing
> pushes against them. In S2 the only `Light(Green)` comes at 0 ms with the
> tunnel empty; what S2 really checks is J2 and D8 (W stays green through the
> platoon, and releases only after the last waiting car has entered). P2's
> real challenges are S3, S4, S5 and S8, where an end waits while cars are
> inside.

## 3. Test implementation

### 3.1 Test architecture

*Draft.*
- `tests/test_scenarios.py` holds one parametrized test, which runs every
  `scenarios/*.txt`. A scenario with no `*.expected.txt` next to it fails,
  naming the file, rather than being skipped. For each scenario it:
  1. parses the file (`tests/scenario_runner.py`);
  2. creates a run context (clock, event log, stop flag);
  3. starts the system with every time divided by the speed factor
     (`system.start`);
  4. plays the cars until the run ends (section 3.2);
  5. stops the system and joins every thread;
  6. writes the log, with times multiplied back to real time, to
     `target/scenarios/<name>.actual.txt` in the format tracecheck expects
     (`Out(W, Request)   # 0 ms`);
  7. runs `tracecheck/tracecheck.py --slack 1000` on the pair, and fails if
     its exit code is not 0;
  8. runs the whole-log checks. Until Issue #2 runs, they are P1 (never
     both green), P2 (no `Light(Green)` while the count of entries, `CarIn`
     or `Violation`, minus `CarOut` is above 0), P6 (every `In(X, Entered)` while X is red, logged
     before `LaneOut(AllRed(X))`, is reported by X as `Violation`; from the
     first entry on red, or `Violation`, to `LaneOut(Alarm)` no light turns
     green, and the alarm does follow) and P7 (no `Light(Green)` after
     `LaneOut(Alarm)`). An entry on red logged after `LaneOut(AllRed(X))` is
     not required to be reported: X may already be in `Alarm` (D10). The
     checks have their own tests (`tests/test_log_checks.py`).
     In Issue #2 they replay M2's projected events to reconstruct
     `Operating` modeled lights `light_W`/`light_E`, `expected_exit`, occupancy `n`, and `alarm_latched` across the whole log,
     and check P1 (never both green), P2 (no `LaneOut(Light(d, Green))` while `n > 0`,
     counting both `LaneIn(Entered(d))` and `LaneIn(Entered(d, unreported))`
     **once** each even when classified as `Violation`, decrementing `n`
     **only** for exits M2 accepts in `Operating` matching `expected_exit`
     while `n > 0`, and freezing `n` in `Alarm`), P6 (every `LaneIn(Entered(d))`
     or `LaneIn(Entered(d, unreported))` in `Operating` with `light[d] = Red`
     is immediately followed **in M2's projected events** by `LaneOut(Violation(d))`
     and ordered `T26` shutdown outputs before any next M2 input, with no
     `Light(..., Green)` from that entry onward), and P7 (no `Light(..., Green)`
     from the start of `T25`/`T26` or `LaneOut(Alarm)` onward). (Omitted-input
     and atomic-action checks for inputs not projected into the log are
     additionally verified by Issue #2 transition tests.)
- `REPEAT=n` runs every scenario n times. CI runs `REPEAT=10` for S5, as
  criterion 4 requires.
- The comparison is never reimplemented in the tests: tracecheck is the only
  oracle for expected logs.
- The one command (README) runs `ruff check .`, `ruff format --check .`,
  `mypy` and `pytest`.

### 3.2 The fake environment

*Draft.* The environment is everything outside the controller. It is fake, and
it is part of the test.
- **`EndHardware` (one thread per end).** Stands for the sensors and the light
  of one end, and for the line of cars at its stop line.
  - On an arrival it sends `CarWaiting` to its `EndController`, except for a
    `sneaks` car.
  - Under the Issue #1 contract (Issue #2), `EndHardware` **successfully
    enqueues** `CarWaiting` before reporting `Entered(d, reported=True)` for
    non-`sneaks` cars, sends `Entered(d, reported)` and `Exited(d)` directly
    to `LaneCoordinator` over one FIFO link per end, and **successfully
    enqueues** `Entered` before handing the car over to the exit `EndHardware`
    thread (proving per-car entry-before-exit causally, independent of
    crossing time). It receives `Light(Green)` / `Light(Red)` asynchronously
    from `LaneCoordinator`.
  - While its light is green, the first car in line drives in `headway` ms
    after the later of two moments: the light turning green, and the car
    becoming first in line (its arrival if no car is ahead of it, otherwise
    the moment the car ahead of it drives in). The hardware then sends
    `Entered` (directly to `LaneCoordinator` in Issue #2) and hands the car to
    the other end's hardware. If the light turns red before that moment, the
    car stays at the stop line and waits for the next green.
  - Every car that drives in, on green or not (`runs_red`, `sneaks`), is
    handed over the same way, and that end's hardware sends `Exited` `cross`
    ms later (unless the car is `stuck`).
- **Deterministic causal scheduling (Issue #2).** For S13 and S14, the
  Issue #2 test harness provides causal gates (`grant_ready`,
  `shutdown_prefix_logged`, `siren_enqueued`, `enqueue_confirmed`,
  `dequeue_confirmed`, each with a bounded failure path) so `RequestGreen`
  delivery relative to `T26` and `LaneOut(Alarm)` is deterministic without
  assumed wall times. Both S13 and S14 prove M2 receipt via
  `LaneIn(RequestGreen(W))` in `Alarm` observed by a separate bounded
  observer (sender `Out` alone is insufficient).
- **Faults, per car.**
  - `stuck`: the car never leaves, so there is no `Exited`. Cars do not
    overtake (SPEC §2.4), so no car that entered behind it, in the same
    direction, leaves either.
  - `stall`: the car never drives in, and blocks the line.
  - `runs_red <ms>`: the car drives in `<ms>` after arriving, whatever the
    light. It does not overtake: if a car is still ahead of it then, it
    drives in as soon as it is first in line.
  - `sneaks`: no `CarWaiting` is sent, and the car drives in at once,
    whatever the light, past any line at the stop line.
- **Siren.** A fake that only records `Alarm`.
- **The test driver.** It plays the arrivals on the test's own thread, at
  their scenario times divided by the speed factor. The run ends when the log
  has been quiet for `QUIET` = `MAX_GREEN` + 2 s. That is long enough for any
  pending timer (`CROSS_TIMEOUT` or `MAX_GREEN`) to fire and be logged.
- The fake hardware talks to the controller only through the controller's
  inboxes, so real drivers could replace it without changing anything else.

### 3.3 Scenario files and expected logs

*Draft.* A scenario file is `scenarios/<id>_<name>.txt` (for example
`s1_main.txt`), with one item per line. `#` starts a comment, and the file
starts with a comment giving the id and what it checks.

```text
# S7: red-light runner, after waiting (E2, P1, P6, P7; adds T9, T26)
cross = 10500                    # optional: fake crossing time, ms (default 10500)
headway = 2000                   # optional: time to drive in from the head of the line (default 2000)
car 1 at 0 from w                # arrives at the west stop line at 0 ms
car 2 at 5000 from e runs_red 1000
```

- **Arrivals.**
  - `car <n> at <ms> from <w|e> [stuck | stall | runs_red <ms> | sneaks]`
  - `cars <n>-<m> at <ms> every <ms> from <w|e>`: cars n to m, the first at
    `<ms>`, then one every `<ms>`.
- **Why `cross` defaults to 10 500 and not 10 000.** With a 2 000 ms headway,
  a 10 000 ms crossing would make a car leave at one end at exactly the moment
  another enters at the other. Those are events on different threads, so their
  order in the log would be random. 10 500 is still "about `CROSS`".
- **The expected log** is `scenarios/<id>_<name>.expected.txt`, in the
  notation of `tracecheck/README.md` (`...`, `or`, labels, `within`/`after`),
  and uses the messages of SPEC.md Table 4. It is written by the
  `derive-expected-log` skill in a fresh session, or by hand, from SPEC.md and
  this file only, and then reviewed by a member. Each line cites its
  transition (`# T6`), distinguishing an emitted `LightApplied`/`AllRed`
  notification (`LaneOut`) from its processing by M1 (`T3b`/`T8a`/`T8b`/`T11`),
  and each time bound cites its property and named time (`# P5: CROSS_TIMEOUT`).
  S1's expected log is copied from SPEC.md Figure 4.
- **Spacing rule.** No scenario may depend on the order of two events on
  different threads that are less than `ORDER_MARGIN` = 500 ms apart (log
  time), the same margin as the airlock's. Where events do happen together
  (S5), the expected log lists every allowed order.

### 3.4 Testing on real threads

#### Time constants

*Draft.*

| Name | Value | Kind | Meaning |
|---|---|---|---|
| `CROSS_TIMEOUT` | 20 000 ms | required (SPEC P5) | a car not out by then raises the alarm |
| `MAX_GREEN` | 30 000 ms | required (SPEC P4) | longest green while the other end waits |
| `WAIT_LIMIT` | 70 000 ms | required (SPEC P3) | `MAX_GREEN` + 2 × `CROSS_TIMEOUT` (logical bound; generalized elapsed bound adds explicit `RUNTIME_BUDGET`) |
| `cross` | 10 500 ms (default) | test | fake crossing time, "about `CROSS` = 10 s" |
| `headway` | 2 000 ms (default) | test | time for the first car in line to drive in |
| `SPEED` | 10 | test | the system and the environment run 10× faster; the log is converted back |
| `SLACK` | 1 000 ms (log time) | test | how late a `within` bound may be (`tracecheck --slack 1000`) |
| `ORDER_MARGIN` | 500 ms (log time) | test | smallest gap between events on different threads whose order a scenario relies on |
| `QUIET` | 32 000 ms (log time) | test | the run ends after this long with no new log line |
| `REPEAT` for S5 | 10 | test | runs of the race scenario |
| `QUEUE` | 16 | implementation (SPEC §3.4) | capacity of each inbox; a full inbox is a bug and fails loudly (`put` with a timeout) |
| `POLL` | 100 ms (real, not scaled) | implementation (SPEC §3.4) | how often a thread blocked on its inbox checks the stop flag |
| `PUT_TIMEOUT` | 1 s (real, not scaled) | implementation (SPEC §3.4) | how long `send` waits on a full inbox before failing with `queue.Full` (the test fails with it) |
| `JOIN_TIMEOUT` | 2 s (real, not scaled) | implementation (SPEC §3.4) | how long stopping the system waits for each thread; a thread still alive fails the test |

**Why `SPEED` = 10 and `SLACK` = 1 000 ms.**
- At ×10, a crossing takes about 1 s of real time and a headway 0.2 s, so the
  slowest scenario (S4, about 110 s of log time) runs in about 11 s, and the
  whole suite in about a minute.
- `SLACK` is measured in log time: 1 000 ms of log is 100 ms of real time,
  about 20 times Python's thread switch interval (5 ms, the GIL). The airlock
  uses 500 ms with Rust and Java threads; we double it for the GIL.
- `ORDER_MARGIN` stays at the airlock's 500 ms (50 ms real). Events that
  close are never causally ordered across threads, so a margin smaller than
  the slack is enough.

**How to run.**
- `pytest` runs all the scenarios.
- `REPEAT=10 pytest -k s5` repeats the race.
- `python tracecheck/tracecheck.py --slack 1000 --dir scenarios target/scenarios`
  checks the logs by hand after a run.
