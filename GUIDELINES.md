# Group 17 – Working Guidelines (Assignment II, Project 7)

**Controller:** single-lane tunnel with traffic lights at both ends.
**Deadline:** December 9 (repository complete), then demo + oral discussion.
**Reference:** the airlock worked example - <https://github.com/joaopascoalfariafeup/airlock>.

This file records how we work and what we have already decided. Changes to it,
like changes to SPEC.md, TEST.md and AGENTS.md, go through a reviewed pull request.

---

## 1. Decisions already taken

| Id | Decision | Notes |
|----|----------|-------|
| G1 | **Language: Python 3.12** | `pytest`, `ruff`, `mypy --strict`. Dedicated `threading.Thread`s, no `asyncio`. |
| G2 | **Agent: GitHub Copilot in agent mode** (course default) | Context file: `AGENTS.md` (read by Copilot; same name as the airlock). |
| G3 | **Tunnel occupancy by counting** | Entry and exit sensors at each end; the coordinator keeps the car count. |
| G4 | **Lights: Red / Green only** | No amber. Safety comes from "drain before switching direction". |
| G5 | **Fairness: `MAX_GREEN` when the other end is waiting** | A green end may stay green while cars keep coming, but turns red after `MAX_GREEN` if the other end waits. This is what makes the bounded wait provable. |
| G6 | **A car entering on red raises an alarm and is logged** | Treated as a fault (exception flow). |

Any new modelling or scope decision is discussed in the group first and recorded
as a design decision (D1, D2, …) in SPEC.md.

---

## 2. The model (starting point for SPEC.md)

### Components (active objects)

Each component has its own OS thread and **one** bounded, blocking inbox
(`queue.Queue(maxsize=N)`, read with `get(timeout=...)`) that receives messages
from all its senders.

| Component | Role |
|-----------|------|
| `WestEnd` | Controller of the west end: reads its sensors, drives its light. |
| `EastEnd` | Same state machine as `WestEnd`, for the east end. |
| `LaneCoordinator` | Owns the shared resource: the lane direction and the car count. Grants and revokes the lane. |

### Sensors and actuators (per end)

- **Waiting sensor** – a car is at the stop line.
- **Entry sensor** – a car entered the tunnel at this end.
- **Exit sensor** – a car left the tunnel at this end.
- **Traffic light** – `Red` / `Green`.
- **Alarm** – a shared alarm output (can be modelled as a message to an alarm actuator).

### Shared resource protocol (to refine in SPEC.md)

1. A car waits at an end → that end sends `Request` to the coordinator.
2. If the lane is free (count = 0) or already flowing in that direction with no
   one waiting on the other side, the coordinator sends `Grant`; the end turns
   `Green`.
3. When `MAX_GREEN` expires and the other end is waiting, the coordinator sends
   `Revoke`; the end turns `Red` and replies `Released`.
4. The coordinator waits until the count drops to 0 (the last car has left) and
   only then grants the other end.
5. If a car does not exit within `CROSS_TIMEOUT`, or a car enters on red →
   both lights `Red`, `Alarm`.

### Starting properties (refine, name every time, give it a value)

| Id | Kind | Property (draft) |
|----|------|------------------|
| P1 | Safety | The lights are never `Green` at both ends at the same time. |
| P2 | Safety | An end turns `Green` only when the tunnel is empty or already flowing in its direction – never against cars still inside. |
| P3 | Bounded response | A car waiting at an end gets `Green` within `WAIT_LIMIT`, assuming the cars inside exit within `CROSS_TIMEOUT` and no alarm comes first. `WAIT_LIMIT` is derived from `MAX_GREEN` + `CROSS_TIMEOUT` (+ margins) and the derivation is written down. |
| P4 | Timing | A `Green` end turns `Red` within `MAX_GREEN` of the other end starting to wait. |
| P5 | Robustness | A car not seen exiting within `CROSS_TIMEOUT` of entering raises the alarm (both `Red`) at that moment and only then. |
| P6 | Robustness | A car entering at a `Red` end raises the alarm and is logged. |

Every "within T" property states its environment assumptions and faults, as
the airlock's P2 does ("unless an alarm comes first").

**Prefer a small, explicitly simplified model with thorough tests over a
realistic one with incomplete verification.** Write what we leave out in
"Constraints, assumptions and exclusions".

### Planned scenarios (order of implementation)

| Id | Scenario | Mainly challenges |
|----|----------|-------------------|
| S1 | One car crosses west → east, empty tunnel | main journey, P2 |
| S2 | A platoon of cars in the same direction | counting, staying green |
| S3 | A car waits at the other end; lane drains, then switches | P1, P2 |
| S4 | Continuous traffic on one side, a car waits on the other | P3, P4 (`MAX_GREEN`) |
| S5 | Race: both ends request at the same moment (run several times; expected log with `or`) | P1, concurrency |
| S6 | Car stuck / missing exit event | P5 |
| S7 | Car runs the red light | P6 |

The final list lives in TEST.md, with the transitions each scenario adds.

---

## 3. Repository layout (mirrors the airlock)

```
README.md                      overview, setup, the one command
GUIDELINES.md                  this file
SPEC.md                        requirements + design (5–10 pages, Mermaid diagrams)
TEST.md                        test plan
AGENTS.md                      agent context file (rules for Copilot)
AGENT_LOG.md                   agent log + review checklist + what we copied
RETROSPECTIVE.md               at the end
pyproject.toml                 pytest / ruff / mypy configuration
.github/copilot-instructions.md  points Copilot to AGENTS.md
.github/skills/                add-scenario, derive-expected-log, review-state-machine (adapted)
.github/workflows/ci.yml       CI: ruff, ruff format, mypy, pytest
.github/pull_request_template.md  ids served + review checklist
docs/assignment/               assignment PDF and kickoff slides
docs/reviews/                  state machine conformance reports
scenarios/                     <name>.txt and <name>.expected.txt
tracecheck/                    copied from the airlock, unchanged
src/tunnel/                    controller code
tests/                         test driver + one test that runs every scenario
target/                        actual logs (git-ignored)
```

Anything copied or adapted from the airlock is recorded in the agent log, and
we must be able to explain it.

---

## 4. Architecture rules (also go into AGENTS.md)

- **Decision functions are pure:** `step(state, event) -> (new_state, outputs)`,
  with no I/O, threads, clock or logging inside. They are reviewed line by line
  against their state machine diagram.
- **Fake hardware:** the controller talks to the world only through queues;
  fake sensor/actuator threads and a test driver stand in for the hardware and
  the cars.
- **Event log:** every message between components is logged with its time;
  tests compare it with the expected log using `tracecheck`.
- **Time:** the real clock, with all times passed in at start-up so tests can
  run faster with shorter times. Python threads take turns (GIL), so we use a
  wider `SLACK` and a smaller speed-up than the airlock; both values are chosen
  and justified in TEST.md.
- **Code ids:** `# Implements: P1, T3` in code, `# Verifies: P1, S3` in tests.

### Forbidden

- Unbounded queues (`queue.Queue()` without `maxsize`), `asyncio`, thread pools.
- State shared between components other than the event log and the run context
  (clock, stop flag); mutable module-level globals.
- Bare `except:`, `except Exception: pass`, swallowed errors.
- Any library outside the standard library, `pytest`, `ruff` and `mypy`
  without the teachers' approval.
- Timers that are never cancelled; blocking `get()` without a timeout.

---

## 5. How we work

### Phase 1 – Specify (before any controller code)

SPEC.md v1, TEST.md v1 and AGENTS.md first. Every item has an id (J, A, E, P,
D, M, T, S) and the ids are cited across documents, code and tests.

### Phase 2 – Generate, verify, refine (one scenario at a time)

1. Add the scenario file and its expected log; run the tests; **see it fail**.
2. Let the agent implement just enough to pass, **without changing the expected log**.
3. Refactor, with all the scenarios as a safety net.
4. After any change to a decision function, run the `review-state-machine` check.

When a test fails, check it against the **specification first**: the
code, the expected log or the spec may be the one that is wrong. A scenario
that fails unexpectedly is reduced and kept as a regression test.

### Independent oracles

- We write the properties.
- Expected logs are written by us, or drafted by an agent session **that has
  not seen the code** (`derive-expected-log` skill), and then reviewed by us.
- Never write an expected log from the program's output.
- The session that writes the code does not write its expected logs.

### Tests are good enough when

- the scenarios cover every journey and flow (J, A, E);
- they cover every state and transition of every state machine;
- every property is challenged by a scenario and checked from the log;
- the race scenario is run multiple times (`REPEAT=n pytest`);
- each state machine's code has been reviewed against its diagram, including
  the events it must ignore.

Keep a traceability matrix (requirement/transition → scenario) in TEST.md.

### The one command

`pytest` runs every scenario through `tracecheck`; `ruff check` and
`mypy --strict` report no warnings. CI runs all three on every pull request.

### Git and reviews

- Small branches; never push directly to `main`.
- Each PR cites the ids it serves (e.g. "S3: implements T4–T6, verifies P2").
- Each PR is reviewed by another member and passes CI before merge.
- Review checklist for agent changes: timing edge cases, unbounded queues,
  timers not cancelled, error handling, conformance to the state machine,
  ids cited.

### Roles (rotate at least once)

| Role | Owns | Holder (until rotation, Nov 27 – Dec 5) | Holder (after rotation, Dec 5 – Dec 8) |
|------|------|-----------------------------------------|----------------------------------------|
| Oracle | properties, scenarios, expected logs | Rui Martins (v1 SPEC/TEST, S1–S11 baseline) | Lucas Alfonsi (Issue #1 contract & S12–S14 blind oracles, PR #8; peer-reviewed PRs #9, #10, #12) and Margarida Fonseca (S12–S14 oracle review PR #9, S1–S11 migration PR #10, final SPEC/TEST review PR #12); Rui Martins added S15 (PR #11) |
| Controller | decision functions, components, coordinator | Rui Martins (v1 M1/M2, commits `1df325a`–`8524b85`) | Margarida Fonseca (Issue #2 M1/M2 rewrite & state-machine review, PR #10, `44f7f58`/`6ba55f2`); Rui Martins fixed the Issue #3 P4 `MAX_GREEN` timer epoch in `lane_coordinator.py` (PR #11, `6e2b6fa`) |
| Test driver | fake hardware, test driver, log, CI | Rui Martins (v1 `hardware.py`, `scenario_runner.py`, `log_checks.py`, CI) | Lucas Alfonsi (Issue #1 controlled-delivery repro harness `test_issue1_repro.py`, PR #8), Margarida Fonseca (Issue #2 direct-sensor `hardware.py` & `test_issue2_protocol.py` causal gates, PR #10), and Rui Martins (Issue #4 `log_checks.py` port & Issue #3 `test_issue3_max_green.py`, PR #11) |

Rotation date: **2026-12-05** (handover after S1–S11 v1 baseline passed at `8524b85`, recorded across PRs #8–#12).

### Contribution and peer-review history

- **Historical baseline on `main` (2026-11-27 – 2026-12-05, `0e4c431`–`8524b85`):** Initial scaffold, v1 SPEC/TEST, S1–S11, and v1 controller/test driver were committed directly by Rui Martins prior to the PR-based workflow (`AGENT_LOG.md` entries 1–14).
- **PR-based handovers and peer reviews (2026-12-05 – 2026-12-08):**
  - **PR #8** (Lucas Alfonsi, Issue #1): reproduced both outstanding-grant races and drafted the modeled grant/alarm contract (`AGENT_LOG.md` #15; merged Dec 5 to unblock Issue #2, independently reviewed in `docs/reviews/issue-1-independent-review.md` and peer-reviewed in PR #9).
  - **PR #9** (Margarida Fonseca, Issue #2 prep): S12–S14 oracle reviews (`AGENT_LOG.md` #16); approved by Lucas Alfonsi and Rui Martins; CI green.
  - **PR #10** (Margarida Fonseca, Issue #2): M1/M2 protocol rewrite, S1–S11 migration, S12–S14 tests, and M1/M2 review (`AGENT_LOG.md` #17–#19); approved by Lucas Alfonsi and Rui Martins; CI green.
  - **PR #11** (Rui Martins, Issues #3 & #4): whole-log checker port, S15, and P4 `MAX_GREEN` timer epoch fix (`AGENT_LOG.md` #20–#23); approved by Margarida Fonseca; CI green.
  - **PR #12** (Margarida Fonseca, Issue #5): finalized `SPEC.md` and `TEST.md` and recorded the S1–S15 review report (`AGENT_LOG.md` #24); changes requested on `cc49b0a` and approved on `9bb4651` by Lucas Alfonsi (`AGENT_LOG.md` #25); CI green.

---

## 6. Agent log (AGENT_LOG.md)

One entry per significant task:

- date, author, tool and model, skill used (if any);
- goal and context given;
- summary of the prompt;
- what was accepted;
- what was wrong, and how we noticed.

**Each student records at least two agent changes they rejected or corrected.**
Contributions are graded from commits, PRs, reviews and log entries, so
everyone should commit and log their own work.

---

## 7. Schedule (12 days left)

| Dates | Goal |
|-------|------|
| Nov 27 – Nov 29 | SPEC.md v1, TEST.md v1, AGENTS.md, adapted skills, first agent log entries, airlock run locally |
| Nov 30 – Dec 2 | Skeleton (inboxes, log, run context, fake hardware, test driver); S1 passing test-first; CI with pytest + ruff + mypy |
| Dec 3 – Dec 6 | S2–S7 test-first, race runs, fault scenarios, regression tests, state machine reviews |
| Dec 7 – Dec 9 | Final reviews, SPEC/TEST updated, agent log complete, RETROSPECTIVE.md, demo rehearsal |

---

## 8. Grading reminders

| Component | Weight |
|-----------|--------|
| Requirements spec | 10% |
| Design spec | 10% |
| Test spec | 10% |
| Working solution, consistent with specs | 20% |
| Agent context files and logs | 10% |
| Retrospective | 15% |
| Oral discussion and weekly progress | 25% |

Every member must be able to explain, in depth: the properties, the scenarios
and their expected logs, and the decision logic; and the threads and queues
at concept level.
