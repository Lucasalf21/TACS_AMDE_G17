# Agent log

One entry per significant agent task (assignment, section 7). **Each student
records at least two agent changes they rejected or corrected** (mark them
with ✗ in the "Accepted" column). Cite the entry number in the PR.

| # | Date | Author | Tool and model | Skill | Goal (ids) | Context given | Prompt summary | Accepted | What was wrong, and how it was detected |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 2026-11-27/28 | Rui Martins | Claude Code (VS Code extension), Claude Opus 5.5 | none | Analyse the assignment for project 7, write working guidelines, and scaffold the repository after the airlock example (all ids, as skeletons) | the assignment (markdown copy), the airlock repository (README, SPEC.md, TEST.md, AGENTS.md, `java/AGENTS.md`, `java/AGENT_LOG.md`, the skills, `tracecheck/`), the empty group repo | "Analyse the assignment and come up with some guidelines; if you need to make decisions, ask me first", then four modelling/language questions answered by us (G1, G3–G5), the course-default agent and the red-light alarm (G2, G6), "the guideline should go into the repo", "could you structure the repo a bit more", "shouldn't SPEC, TEST and RETROSPECTIVE be inside docs/?" | GUIDELINES.md (decisions G1–G6, draft model, process, schedule); layout copied from the airlock; AGENTS.md and `copilot-instructions.md`; the three skills, adapted; `tracecheck/` and `.gitattributes` copied unchanged; pyproject (pytest, ruff, `mypy --strict`); CI; PR template; SPEC.md/TEST.md as skeletons with *draft* rows; the two PDFs moved to `docs/assignment/`. Changed by us: our suggestion to move SPEC/TEST/RETROSPECTIVE to `docs/` was dropped after the agent pointed out that the assignment requires the worked example's layout (kept at the root) | (a) Some scripted `sed` edits of the skills did not apply because the text spans line breaks; the agent saw this when it grepped the result, and redid them. (b) `mypy` failed on an empty `tests/` folder; seen when the checks were run, fixed by adding a docstring-only `tests/conftest.py`. (c) Found in our review of the branch: `add-scenario` step 4 left out `ruff format --check`; SPEC/TEST were only skeletons; the log had no entries; nothing was committed. |
| 2 | 2026-11-28 | Rui Martins | Claude Code (VS Code extension), Claude Opus 5.5 | none (rules of `derive-expected-log` followed for the S1 log in SPEC Figure 4) | SPEC.md v1 draft (§1–§3.3: J1–J3, A1–A2, E1–E2, P1–P7, M1/M2 with T1–T26, Table 4, D7–D13) and TEST.md v1 draft (S1–S9, matrix, test architecture, time constants); small fixes | our review of the scaffold (gap list, order of work, rules: options before decisions, everything *draft*, no commits), GUIDELINES.md, the airlock SPEC.md §3 | our review pasted as the prompt; then answers to 15 option questions (tie-break, alarm latch, timeout tracking, P2 visibility, release rule, waiting sensor, red runner, times, P4 bound, J4, P7, T8/T18 faults, speed/slack, constants); "take your recommended approach" for the 7 step-2 points | all drafts, marked *draft* for group review; time values derived from an assumed crossing time (our idea of basing `CROSS_TIMEOUT` on crossings), not the agent's first, invented numbers. Rejected/changed by us: an adaptive, learned `CROSS_TIMEOUT` (our proposal) was dropped after the agent explained it breaks P5 checkability and deterministic logs, listed as future work | (a) The agent's first time values had no source; we asked where they came from and it admitted they were chosen only for testability. (b) Its first P4 wording was false when both ends queue during a drain (T24); found by the agent while writing the derivation. (c) Two matrix cells (T6, T17 for S6) were wrong; found by the agent re-deriving the scenarios. (d) Mapping scenarios to transitions showed T8 and T18 unreachable; two faults (sneak, stall) and S8/S9 added. |
| 3 | 2026-11-29 | Rui Martins | Claude Code (VS Code extension), Claude Opus 5.5 | `add-scenario` rules for the red step (scenario + expected log, seen failing); `review-state-machine` still to run | S1 test-first: skeleton (inboxes, run context, fake hardware, test driver, whole-log P1/P2/P7 checks) and M1/M2 transitions T1, T3, T6, T10, T12, T13, T17, T20, T22; SPEC §3.4 draft | SPEC.md, TEST.md, AGENTS.md, the skills, `tracecheck/README.md` | "Check this repo, see what you have to do, and start with the first code implementation" | *to be reviewed by us*. Expected log of S1 copied from SPEC Figure 4 (transition ids added as comments, no line changed). Red step seen: tracecheck "line 3 expects In(W, CarWaiting), but the log has ended" with only the hardware started. Green: the one command passes; `REPEAT=10 pytest -k s1` 10/10 | Flagged by the agent: SPEC.md says no controller code before the group's review of SPEC/TEST, and §3.4 was a TODO; it went ahead at our request and drafted §3.4. Choices for us to confirm: timers kept in the coordinator's thread; M2's `step` takes `times` as a third argument; `PUT_TIMEOUT` and `JOIN_TIMEOUT` added (not in TEST.md 3.4) |

## Copied or adapted from the airlock worked example

| What | From | How it was adapted |
|---|---|---|
| `tracecheck/` | airlock `tracecheck/` | unchanged |
| `.github/skills/*` | airlock `.github/skills/*` | tunnel wording, Python commands, our decision ids |
| `AGENTS.md` | airlock `AGENTS.md`, `java/AGENTS.md` | Python 3.12 rules, tunnel components |
| SPEC.md / TEST.md structure | airlock SPEC.md / TEST.md | section structure only; content ours |
| `.gitattributes` | airlock | unchanged |

## Code review checklist

- [ ] Each decision function matches its state machine (SPEC.md 3.3), transition by transition, and ignores every other event
- [ ] Timing edge cases: `<` or `<=`, and events closer than the test margin
- [ ] A late or unexpected message is ignored (or raises the alarm, where specified) in every state
- [ ] The lane is granted to the other end only when the count is 0 (P2)
- [ ] Every timer is cancelled or replaced when its state is left
- [ ] No swallowed exception, no bare `except:`
- [ ] Bounded queues only; `get`/`put` with timeouts; no shared state between components
- [ ] Every thread stops when the stop flag is set
- [ ] `match` on messages is exhaustive (`assert_never`) or has an explicit ignore branch
- [ ] The change cites the ids it serves, and the tags are on the right code
