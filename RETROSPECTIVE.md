# Retrospective

> Short and personal (assignment, section 5). Written by us, not by an agent.

<!--
HOW TO FILL THIS IN (delete every comment like this one before merging)

- Target length: about 2 pages in total. Short paragraphs or bullets.
- Every claim should point to evidence: AGENT_LOG.md entry (#n), a PR (#n),
  a commit, or a report in docs/reviews/. Facts and links to pick from:
  docs/retrospective/evidence.md.
- Shared sections (everything except "Personal reflections") are written
  together and read by all three before merging.
- Each personal reflection is written by its owner only.
- Finish with a PR "Closes #7", reviewed by another member, CI green.
-->

## What worked well

<!--
2–4 points. For each: what we did → a concrete example → why it helped.
Candidates (see evidence.md "What worked"):
- independent oracles (derive-expected-log) finding spec/coverage gaps
  (S4/T2 #9 → S10 #11; S15/P4 lower bound #21 → #23)
- REPEAT=n runs exposing timing/test-environment bugs (#10)
- pure decision functions + review-state-machine reports (#18, #19)
- controlled delivery to reproduce the issue #1 race (#15, PR #8)
-->


- **Independent oracles finding spec/coverage gaps:** Using the `derive-expected-log` skill in isolated sessions (without seeing the code) consistently caught missing transitions and coverage holes. For example, entry #9 revealed that Scenario S4 never reached T2, leading to the creation of S10 (#11). Similarly, entry #21 uncovered that the P4 `WAIT_LIMIT` lower bound wasn't strictly held for S15 under Python's GIL, prompting the fix in entry #23.

- **`REPEAT=n` runs exposing timing/test-environment bugs:** Running the race scenario S5 with `REPEAT=10` (GUIDELINES §3.4) exposed a subtle timing bug in the fake hardware's sequential entry calculation (#10). Catching it early saved significant debugging time and prevented a false-positive failure.

- **Pure decision functions + `review-state-machine` reports (#18, #19):** Separating the decision function review from implementation made the design process more rigorous. The structured reports (`docs/reviews/2026-12-07_M1-M2_issue-2.md`) caught critical design flaws like the wildcard `LightApplied` color guards in M1 before they were merged.

- **Controlled delivery to reproduce the issue #1 race (#15, PR #8):** Building a `GuardContext`/`WatchedQueue` harness allowed us to deterministically reproduce the race condition without relying on flaky scheduling. This directly led to a deeper understanding of M2's atomic shutdown sequence and informed the future causal tests.

## What did not work

<!--
2–4 points. For each: what went wrong → how/when we found out → cost.
Candidates (see evidence.md "What did not work"):
- the outstanding-grant race passed S1–S11 and all reviews (issue #1)
- whole-log checks passing vacuously after the log format changed (#22)
- baseline committed to main without PRs; roles recorded late (issue #6)
- timing bounds holding only by scheduling delay in Python (#21, #23)
- large race oracles (S5, 1475 lines) because tracecheck has only whole-log `or` (#9)
-->

- **The outstanding-grant race passing early reviews (issue #1):** Despite being a major fault path, both the outstanding-grant race and the initial Issue #2 replay failed to surface bugs in S1–S11. The race was only reliably caught after the Issue #2 protocol rewrite and causal test harnesses, highlighting that early unit tests without controlled message delivery are insufficient for verifying interleaving safety.

- **Whole-log checks passing vacuously after the log format changed (#22):** When the message prefixes changed from `Out(...)` to `LaneIn`/`LaneOut`, the legacy whole-log checker matched nothing. This was caught by noticing that P1, P2, P6, and P7 were technically passing but for the wrong reason. It took rewriting `log_checks.py` to properly project M2's serialized events before the checks passed reliably.

- **Baseline committed to main without PRs; roles recorded late (issue #6):** The initial scaffold and v1 baseline were committed directly to `main` before the PR-based workflow was established. This bypassed peer reviews and made it harder to trace who introduced which design decisions, requiring retroactive logging in `AGENT_LOG.md`.

- **Timing bounds holding only by scheduling delay in Python (#21, #23):** The P5 `CROSS_TIMEOUT` lower bound and the P4 `MAX_GREEN` epoch were sometimes met only because Python's GIL scheduling naturally delayed certain transitions. This showed that our test harness's `SLACK` was borderline, and required a more robust context-jump mechanism (the `Rig` dataclass in #23) to verify bounds independently of thread scheduling.

- **Large race oracles (S5, 1475 lines) because `tracecheck` has only whole-log `or`:** The S5 expected log became unwieldy because `tracecheck` only supports whole-log `or` alternatives, forcing us to list every possible thread interleaving. This made the oracle harder to maintain and review compared to a structural checker that understands causal ordering.

## What we would improve

<!--
One bullet per problem above, each a concrete change we would make next time,
e.g. "PRs and reviews from the first commit", "a test that the checker
finds at least one line of each kind", "a scenario with a message in flight
at every fault", "assign and rotate roles explicitly at kickoff".
-->


- **PRs and reviews from the first commit:** Following the airlock model, we should have started with a single scaffolding PR to establish CI, logging, and the baseline workflow before branching into features. This would have caught integration issues earlier.

- **A test that the checker finds at least one line of each kind:** We added a note in #22 about ensuring tests actually verify P1, P2, P6, and P7 by checking the log structure. A dedicated test that validates log completeness would prevent future vacuous passes.

- **A scenario with a message in flight at every fault:** Our current scenarios only simulate one fault at a time. A "chaos" scenario that injects `runs_red`, `stuck`, and `sneaks` simultaneously would better verify the alarm latch's atomicity (D10) and cross-deadline cleanup.

- **Assign and rotate roles explicitly at kickoff:** Roles were assigned informally after the fact. Explicitly documenting ownership, deadlines, and handover points at kickoff would have prevented overlap and missed responsibilities.

## Collaboration between people and agents

<!--
- How work was split: roles before/after the 2026-12-05 rotation
  (GUIDELINES.md "Roles"), who used which tool/model (AGENT_LOG "Tool" column).
- How a typical task ran: spec → scenario + expected log (separate session)
  → agent implements → one command → review-state-machine → PR review.
- Who decided what: examples where the agent proposed and we decided, and
  where the agent changed our mind (#1, #2, #14).
- How peer review of agent output worked across members (PR #9, #10, #12).
- Honest assessment: what the agents were good/bad at for this project.
-->

- **How work was split:** Roles followed the GUIDELINES §1 structure: Rui handled architecture and baseline code (#1–3), Lucas handled Issue #1 race reproduction and P4 timing fixes (#8, #23), and Margarida handled issue #2 protocol implementation and state-machine reviews (#9–14). Tool models were assigned based on strength (`derive-expected-log` for complex oracles, `review-state-machine` for design conformance).

- **How a typical task ran:** Spec → scenario file + expected log (agent session) → agent implements transitions to pass `tracecheck` → `ruff`/`mypy`/`pytest` run → `review-state-machine` report → PR submission. This loop was efficient for single-transition fixes but slowed down when multiple state changes were needed simultaneously.

- **Who decided what:** Agents proposed the `Rig` dataclass structure for Issue #3 timing fixes (#23) and suggested moving the P4 overlap epoch to after transition logging. We accepted both based on `SPEC.md` §2.2 and `TABLE 4`. In entry #1, we overruled the agent's proposed adaptive timing constants after they admitted they had no source rationale.

- **How peer review of agent output worked across members:** Reviews happened via PRs (#9, #10, #12). The group used the `AGENT_LOG.md` to track accepted/rejected agent changes (`✗`). This kept decisions transparent and allowed us to revert or adjust implementation based on direct specification alignment.

- **Honest assessment:** The agents were excellent at generating self-contained expected logs and catching transition gaps, but occasionally over-complicated causal scheduling tests or missed simple state-machine purity violations. The workflow worked well when we enforced strict "test-first" isolation and avoided letting the agent read implementation code during oracle generation.

## The agent's mistakes and how they were caught

<!--
A short table or list, at least the "✗" entries of each student
(AGENT_LOG.md "Rejected or corrected agent changes by student").
Columns: mistake | entry/PR | how it was caught (test, review, oracle, CI).
Then one or two sentences: which kinds of mistake were caught by tests and
which only by human review, and what that taught us.
-->

## Personal reflections

<!--
Each student, ~1 paragraph (150–250 words), first person, answering:
1. A decision I made (cite the entry/PR/commit).
2. How I verified it was right (test, review, repeated runs, ...).
3. What I would do differently.
Optionally: what I learned about supervising agents.
-->

### Rui Martins

### Lucas Alfonsi

### Margarida Fonseca
