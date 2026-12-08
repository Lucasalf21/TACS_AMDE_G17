# Issue #1 Baseline Reproduction: Outstanding-Grant Races

- **Baseline commit**: `8524b85` (`Made P6 a safety property and counted red-light runners in P2...`)
- **Branch**: `Lucasalf21/issue-1-repro`
- **Repro test file**: [`tests/test_issue1_repro.py`](../../tests/test_issue1_repro.py)
- **Skill note**: `add-scenario` was reviewed (`TEST.md` / `AGENTS.md`). It targets unforced `scenarios/<name>.txt` + `.expected.txt` files run through `scenario_runner.py`, so it does not directly cover deterministic inbox-level race forcing; the repro is kept as an opt-in pytest module (`ISSUE_1_REPRO=1`) so regular `pytest` collection stays green.

## Commands and Results

- **Opt-in 10x repeat command**:
  ```sh
  ISSUE_1_REPRO=1 REPEAT=10 .venv/bin/pytest -v tests/test_issue1_repro.py
  ```
  - Result: **20 passed in 2.07s** (10/10 runs for schedule (a), 10/10 runs for schedule (b)).
  - Every run verified that all messages were produced by the three distinct OS threads (`coordinator`, `end-W`, `end-E`) running their normal `run()` loops and bounded `queue.Queue(maxsize=16)` inboxes, using only `threading.Event` / `queue.Queue` synchronization with timeouts (no `time.sleep`).

- **Regular suite & static checks** (opt-in repro skipped by default):
  ```sh
  .venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/mypy && .venv/bin/pytest
  ```

## Actual Trace Evidence

### Schedule (a): West applies `Light(Green)` *before* `Alarm` (breaks P2 and P6)

Captured from `target/issue1_repro/schedule_a_run0.actual.txt`:

```text
In(W, CarWaiting)                       # 1 ms
Out(W, Request)                         # 1 ms
LaneOut(Granted(W))                     # 1 ms
In(E, Entered)                          # 1 ms
Out(E, Violation)                       # 1 ms
Out(W, Light(Green))                    # 1 ms
LaneOut(ClearTimer(Cross))              # 1 ms
LaneOut(StopTimer(MaxGreen))            # 1 ms
LaneOut(AllRed(W))                      # 1 ms
LaneOut(AllRed(E))                      # 1 ms
LaneOut(Alarm)                          # 1 ms
Out(E, Light(Red))                      # 1 ms
Out(W, Light(Red))                      # 1 ms
```

`safety_violations()` reports `["P2", "P6"]`: `Out(W, Light(Green))` occurs after `Out(E, Violation)` (car inside, red-entry violation active) and before `LaneOut(Alarm)`.

### Schedule (b): West applies `Light(Green)` *after* `Alarm` (breaks P2 and P7)

Captured from `target/issue1_repro/schedule_b_run0.actual.txt`:

```text
In(W, CarWaiting)                       # 0 ms
Out(W, Request)                         # 0 ms
LaneOut(Granted(W))                     # 0 ms
In(E, Entered)                          # 0 ms
Out(E, Violation)                       # 0 ms
LaneOut(ClearTimer(Cross))              # 0 ms
LaneOut(StopTimer(MaxGreen))            # 0 ms
LaneOut(AllRed(W))                      # 0 ms
LaneOut(AllRed(E))                      # 0 ms
LaneOut(Alarm)                          # 0 ms
Out(E, Light(Red))                      # 0 ms
Out(W, Light(Green))                    # 1 ms
Out(W, Light(Red))                      # 1 ms
```

`safety_violations()` reports `["P2", "P7"]`: `Out(W, Light(Green))` occurs after `LaneOut(Alarm)` (and while the red-light runner from `Out(E, Violation)` is inside), because `Granted(W)` was already enqueued ahead of `AllRed(W)` in West's FIFO inbox.

## Observable Traces, Delivered Commands, and What Is Unobserved

- **Actual traces (observable contract / D9 failure)**: `EndController.run()` logs `Out(W, Light(Green))` (D9) before sending the command, and `LaneCoordinator.run()` logs `LaneOut(Alarm)` before sending `Alarm` and `AllRed`. `safety_violations()` checks these logged lines and detects `["P2", "P6"]` in schedule (a) and `["P2", "P7"]` in schedule (b).
- **Delivered commands**: The test harness consumes `Light` and `SirenCommand.ALARM` directly from `w_hw_inbox`, `e_hw_inbox`, and `siren_inbox`. In both schedules, West delivers `Light(Color.GREEN)` to `w_hw_inbox` ahead of `Light(Color.RED)` (in (a) before `AllRed(W)` is sent; in (b) even after `LaneOut(Alarm)` and `LaneOut(AllRed(W))` have already been logged), and Coordinator delivers `SirenCommand.ALARM` to `siren_inbox` and `Light(Color.RED)` (via `AllRed`) to East.
- **Unobserved in this harness**: Because `EndHardware` and `Siren` threads are not started, physical light actuation (`EndHardware._light` state or whether a waiting car at West actually enters on green), physical siren sounding (`Siren.sounding`), and hardware-timed events (`headway`, `cross`) are unobserved here.

## Mapping to Eventual Tests

The two synchronization points in [`tests/test_issue1_repro.py`](../../tests/test_issue1_repro.py) map directly to the two interleaving windows that eventual regression tests must cover on real M1/M2 threads:
1. **Holding `Granted(W)` at West's inbox (`w_inbox`)** isolates the window where a grant is in flight while East records `Violation`.
2. **Holding vs. releasing `Violation(E)` at the coordinator's inbox (`lane_inbox`)** selects between:
   - **Before-Alarm delivery**: West processes the in-flight grant and delivers `Light(Color.GREEN)` before the coordinator processes `Violation(E)` and logs `Alarm` (currently P2/P6).
   - **After-Alarm delivery**: the coordinator processes `Violation(E)`, logs `Alarm`, and enqueues `AllRed(W)` before West processes the earlier in-flight grant (currently P2/P7).

Eventual tests can drive both schedules with the same bounded-inbox synchronization (without `time.sleep`) and invert the assertions to verify that `safety_violations(texts) == []` and no `Light(Color.GREEN)` is delivered to `w_hw_inbox` in either window.
