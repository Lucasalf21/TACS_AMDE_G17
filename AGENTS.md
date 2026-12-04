# Project rules for AI agents

Single-lane tunnel controller, Python 3.12. Adapted from the airlock worked
example (github.com/joaopascoalfariafeup/airlock), `AGENTS.md` and `java/AGENTS.md`.

Read `SPEC.md` first, then `TEST.md`. They are the reference: if the code and
the specification disagree, **stop and say so**, and do not change a property
or an expected log to make a test pass.

## Architecture

- Three active objects: `WestEnd` and `EastEnd` (same state machine, M1) and
  `LaneCoordinator` (M2), which owns the shared resource: the lane direction
  and the car count. Each has its own `threading.Thread` and **one** inbox,
  a `queue.Queue(maxsize=QUEUE)` that receives the messages of all its senders.
- Each component has a **decision function** that only decides:
  `step(state, message) -> (new_state, actions)`. No I/O, threads, clock,
  logging or randomness inside it. Its thread does what was decided.
- One function starts the system (`system.start`): it creates the queues and
  starts the threads, the fake hardware included, and is given every time
  (`MAX_GREEN`, `CROSS_TIMEOUT`, …) and the fake hardware's settings.
  Components get their queues there, never from each other. It knows nothing
  of the scenario.
- The controller uses only the real clock. Running faster than real time is
  the test driver's job: it gives shorter times, speeds up the environment the
  same way, and converts the log back to real time.
- The environment is the cars, played by the test driver from a scenario file;
  they talk only to the fake hardware (sensors and lights), one thread per end.
- Only the queues and the run context (clock, event log, stop flag) are
  shared; the run context protects the log with a `threading.Lock` and the
  stop flag is a `threading.Event`. Every message is logged, in the format of
  the expected logs (SPEC.md, Table 4).

### Proposed modules (confirm in SPEC.md 3.4)

| Module | Responsibility |
|---|---|
| `src/tunnel/messages.py` | every message, as `Enum`s / frozen `dataclass`es; `__str__` is the log format |
| `src/tunnel/end_controller.py` | M1: decision function + thread of one end |
| `src/tunnel/lane_coordinator.py` | M2: decision function + thread of the coordinator |
| `src/tunnel/hardware.py` | fake sensors/lights of one end (in place of a real driver) |
| `src/tunnel/run_context.py` | clock, event log (locked), stop flag |
| `src/tunnel/system.py` | `start(times, config, context)` / `stop()` |
| `tests/scenario_runner.py` | test driver: parses a scenario file, plays the cars, writes the actual log |
| `tests/test_scenarios.py` | runs every file in `scenarios/` and calls `tracecheck/tracecheck.py`; checks P1 over the whole log |

## Conventions

- One small task at a time. Run the one command before reporting a task as
  finished, and report any failure as it is:
  `ruff check . && ruff format --check . && mypy && pytest`
- Every timing value is a named constant matching `SPEC.md` (required times)
  or `TEST.md` (test and implementation values).
- **Test first**: each task starts from a scenario that fails (its file and
  expected log, from the specification). Implement just enough for it to pass,
  then refactor with every scenario passing.
- **Expected logs are written by the students** (or by a separate session with
  the `derive-expected-log` skill). Propose changes, but never edit them unless asked.
  Never copy an actual log (`target/scenarios/*.actual.txt`) into an expected log.
- A time bound in an expected log (`within 30000 of t1`) is a required time of
  `SPEC.md`, named in a comment (`# P3: WAIT_LIMIT`).
- Tests on threads keep wide margins: no scenario may depend on the order of
  two events closer than the margin set in TEST.md; where events may happen
  together, the expected log lists every allowed order (`or`).
- Every failure found by a test becomes a regression scenario.
- **Traceability**: ids J, A, E, P, M, T, D, S. Code carries
  `# Implements: T3, P2`; tests carry `# Verifies: S3, P2`. Every change says
  which ids it serves.
- Handle messages with `match` statements over `Enum`s / dataclasses, ending in
  `case _: assert_never(...)` (typing) where exhaustive, or an explicit
  "ignored" branch (D: ignored events) – never a silent fall-through.
- Type hints everywhere (`mypy --strict` must pass).

## Forbidden

- Unbounded queues: `queue.Queue()` without `maxsize`; `SimpleQueue`; lists used as queues between threads.
- Blocking `get()`/`put()` without a timeout.
- `asyncio`, thread pools, `multiprocessing`, virtual-thread-like constructs.
- Shared state between components other than the run context (clock, log,
  stop flag): send a message instead. No mutable module-level globals.
- Locks or `threading` primitives inside the components (they share nothing).
- Sleeping, reading the clock or logging inside a decision function.
- Bare `except:`, `except Exception: pass`, or any swallowed exception.
- `time.sleep` to "wait for" another thread in tests (wait on the log/queue with a timeout).
- Timers left running when their state is left. For the cross timer this means
  every deadline, not only the oldest: entering `Alarm` clears them all (T25, T26).
- Any library beyond the standard library, `pytest`, `ruff` and `mypy`
  without the teachers' approval.
- Editing `tracecheck/` (provided by the teachers).

## Skills

`.github/skills/`: `add-scenario` (test first, step 1), `derive-expected-log`
(fresh session, no code), `review-state-machine` (after any change to a
decision function). Record in `AGENT_LOG.md` which skill each task used.
