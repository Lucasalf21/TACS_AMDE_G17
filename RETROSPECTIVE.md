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

- **Independent oracles found gaps that the passing tests did not.** Expected logs drafted by `derive-expected-log` sessions that had not seen the code found real gaps:
  - **S4/T2:** S4's oracle showed that S4 never reaches T2, though TEST.md said it did (#9). We added S10 to test T2 on its own rather than change S4's reviewed log (#11).
  - **S15/P4:** S15's oracle showed that SPEC.md did not guarantee P4's lower bound from E's own green, because T24 started `MAX_GREEN` at the grant (#21). A later oracle session found the epoch was still read before `Light(E, Green)` was logged (#22). We fixed that in `6e2b6fa` (#23, PR #11).

- **`REPEAT=n` runs exposed a test-environment bug.** S4 with `REPEAT=10` failed 9 of 10 runs (#10). The bug was in the fake hardware, not the controller. It timed each car's entry from when the previous entry was *observed*, so small delays added up to about 1 100 ms of log time after 20 cars, and exits crossed the next arrival. A single run would have passed and hidden it.

- **Pure decision functions made `review-state-machine` reviews precise.** Because `step` has no I/O, a review can check each transition against the SPEC figures one at a time. Margarida's issue #2 review found two guard errors in M1 (#18, [report](docs/reviews/2026-12-07_M1-M2_issue-2.md)):
  - T3b accepted any `LightApplied` color, instead of only Green.
  - T8a/T8b accepted any color, instead of only Red.

  Both were fixed with regression tests in `6ba55f2` before PR #10 was merged (#19).

- **Controlled delivery reproduced the issue #1 race.** PR #8's harness (`_WatchedInbox` and `_Rig` in `tests/test_issue1_repro.py`) controlled when inbox messages were delivered. It reproduced the outstanding-grant race 10/10 in both orders, green before alarm and green after alarm, with no sleeps (#15, [baseline repro](docs/reviews/issue-1-baseline-repro.md)). Later causal tests reused the same idea: issue #2's `WatchedQueue`/`GateContext` and issue #3's clock-jumping tests (#23).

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

- **The outstanding-grant race passed S1–S11 and every review (issue #1).** No scenario put a grant in flight at the moment of a violation. The race was found by audit, not by a test. Fixing it needed a protocol redesign across PRs #8–#10 and new expected logs for all of S1–S11 (#19). This was the most expensive gap in the project.

- **Whole-log checks passed vacuously after the log format changed (#22).** PR #10 changed `Out(W, Light(Green))` to `LaneOut(Light(W, Green))`. After that, the old P1/P2/P6/P7 checks matched no line at all, and they still "passed" on main. A checker that found nothing looked the same as a checker that passed. We only noticed by counting the line kinds in the actual logs. We then rewrote `log_checks.py` to replay M2's `LaneIn`/`LaneOut` lines, and 14 of its 19 tests failed before the fix.

- **The baseline went to main without PRs, and roles were recorded late (issue #6).** Entries 1–14 and the whole v1 baseline (SPEC/TEST, S1–S11, M1/M2, test driver) were committed straight to main by one person. Nobody else reviewed the v1 protocol, which is the one that contained the issue #1 race. Roles and the 2026-12-05 rotation were only written down at the end (PR #13). PR #8 was also merged by its author without a GitHub review.

- **Timing bounds held only through scheduling delay (#21, #22, #23).** In S15, E's green lasted 30 002–30 052 ms. The P4 lower bound held only because the timeout fired a little late; nothing guaranteed it. The clock-jumping thread tests of #23 made the failure repeatable: E turned red 2.80 s after its green instead of 3.0 s. Only then did we fix the epoch.

- **Race oracles were very large (#9).** S5's expected log is 1 475 lines (2 outcomes × 25 orders), because `tracecheck` only supports whole-log `or`. That made it hard to review, and its first issue #2 migration draft had ordering and syntax errors (#19).

## What we would improve

<!--
One bullet per problem above, each a concrete change we would make next time,
e.g. "PRs and reviews from the first commit", "a test that the checker
finds at least one line of each kind", "a scenario with a message in flight
at every fault", "assign and rotate roles explicitly at kickoff".
-->

- **A scenario with a message in flight at every fault.** For each alarm path (violation, stuck car), we would add one scenario where a grant is still in flight when the fault happens.
- **A test that the checker finds at least one line of each kind it checks.** Run on a real log, so a format change fails loudly instead of passing silently.
- **PRs and reviews from the first commit, baseline included, and no self-merges.** We would also assign roles and the rotation date at kickoff and record them in GUIDELINES.md then.
- **Test every lower time bound with a controllable clock from the start.** For each bound, we would check where the timer's epoch is read relative to the log line the property counts from, instead of trusting `REPEAT` runs. P5 has the same shape and was left as specified (#23).
- **Race scenarios with one race each.** We would keep all other events further apart than `ORDER_MARGIN`, so each `or` stays small. `tracecheck/` cannot be changed, so the fix has to be in how scenarios are designed.


- **PRs and reviews from the first commit:** Following the airlock model, we should have started with a single scaffolding PR to establish CI, logging, and the baseline workflow before branching into features. This would have caught integration issues earlier.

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

**Roles.**
- **Lucas** reproduced the issue #1 race and drafted the new grant/alarm contract with blind S12–S14 oracles (#15, PR #8). Later he reviewed PR #12 and recorded the roles and review history (#25, PR #13).
- **Margarida** reviewed the S12–S14 oracles (#16, PR #9), rewrote M1/M2 for issue #2 and migrated S1–S11 (#17–#19, PR #10), and finalized SPEC/TEST (#24, PR #12).
- **Rui** baseline and did issues #3 and #4: the checker port, S15 and the P4 epoch fix (#20–#23, PR #11).

Each of us used a different tool:
- **Rui:** Claude Code with Claude Opus 5.5.
- **Lucas:** Codex with Orca and the Antigravity CLI, using Gemini models, with GPT-6.2 for independent review.
- **Margarida:** OpenCode with GPT-5.6.

**A typical task.** A typical task went through these steps:
1. The spec.
2. A scenario file, written in the main session.
3. An expected log, written by a separate `derive-expected-log` session that never saw the code.
4. A red step: the scenario seen failing in `tracecheck`.
5. The agent implements.
6. The one command, then `REPEAT=10`.
7. A `review-state-machine` report.
8. Review of the PR by another member.

This loop worked well for single-transition changes. It slowed down when both machines changed together: issue #2 changed M1 and M2 at once, and every S1–S11 expected log had to be derived again (#19).

**Who decided.** We decided what to do next; the agents proposed how. For each open spec question, the agent listed options and we chose. Sometimes the agent changed our minds:
- We dropped our idea of moving SPEC/TEST into `docs/` after the agent showed that the assignment requires the worked example's layout (#1).
- We dropped our adaptive `CROSS_TIMEOUT` after the agent showed that it would break P5 checkability and deterministic logs (#2).

Other decisions were ours, from options the agent gave us:
- Making P6 a safety property, and counting red-light runners in P2 (#14).
- Taking the P4 epoch after logging (#23).

**Peer review.** Agent output was reviewed through PRs:
- Lucas and Rui approved PRs #9 and #10.
- Margarida approved PR #11.
- Lucas requested changes on PR #12 after checking it against the tree. He found a citation of `docs/reviews/issue-1-oracles/` for S15, which is not there, broken `AGENT_LOG.md` columns and stale v1 notes. All were fixed in `9bb4651` before he approved (#24, #25).

The `✗` marks in `AGENT_LOG.md` (#25) keep every rejected or corrected agent change traceable.

**Assessment.** The agents were good at deriving expected logs from the spec alone, at finding transition and coverage gaps, and at keeping to the one-command loop. They were weak on semantic accuracy: values with no source (#2), wrong citations (#25), and claims the harness did not support (#15). No mistake in the table below was caught by a test. Every one was caught by a person or by a review.

## The agent's mistakes and how they were caught

| Who | Mistake | Entry / PR | Caught by |
|---|---|---|---|
| Rui | invented time values with no source | #2 | asking where they came from |
| Rui | unimplemented transitions reported as review findings | #4 | reading the draft entry |
| Rui | module-level mutable list + quoted aliases in tests | #23 | code review vs AGENTS.md "Forbidden" |
| Lucas | physical-actuation claim in the repro | #15, `cd1656c` | checking the harness |
| Lucas | fresh-arrival S14 instead of pending grant | #15, `24f05f0` | comparing with issue #1 |
| Lucas | hallucinated citations, broken log columns, stale v1 notes in PR #12 | #25 | PR review against the tree |
| Margarida | S13/S14 atomicity/order wording | #16, `aa20ca0` | line-by-line vs SPEC §2.2/3.1/3.3 |
| Margarida | M1 wildcard `LightApplied` guards (T3b/T8a/T8b) | #18/#19, `6ba55f2` | `review-state-machine` |
| Margarida | PR #12 first draft | #24 | peer review |

Some structural code bugs were caught by tools, such as the `review-state-machine` and the AGENTS.md checklist. Whereas, semantic bugs, like wrong scenario descriptions, required human review.

## Personal reflections

<!--
Each student, ~1 paragraph (150–250 words), first person, answering:
1. A decision I made (cite the entry/PR/commit).
2. How I verified it was right (test, review, repeated runs, ...).
3. What I would do differently.
Optionally: what I learned about supervising agents.
-->

### Rui Martins

My clearest decision in this project was choosing when to start the `MAX_GREEN` timer in M2. Version 1 started the epoch at the grant, before `Light(E, Green)` was logged, which meant P4's lower bound would only hold through GIL scheduling delay, meaning it was never guaranteed.

When the `derive-expected-log` session for S15 flagged this, the agent proposed two options:
  1. keep the epoch at the grant
  2. move it to after the transition was logged.
  
After consideration, I chose the first option because the SPEC measures P4 from when the green light is applied and the log line is the only observable proxy for that moment.

What I would do differently: start with PRs from the very first commit. The baseline went straight to main, which meant I was the only reviewer of the initial protocol design. With the use of PRs, some of the issues detected later on might have been caught earlier.

### Lucas Alfonsi

### Margarida Fonseca

My main contribution was the Issue #2 protocol change and the migration from
the v1 controller to the final M1/M2 model. I reviewed the S12–S14 oracle
proposals in PR #9, implemented the direct sensor and modeled-light protocol
in PR #10, and then derived the S1–S11 expected logs independently
(AGENT_LOG #16–#19). During the state-machine review, I found that M1
accepted `LightApplied` messages with the wrong color in T3b, T8a and T8b.
The guards were corrected and covered by regression tests before PR #10 was
accepted (`6ba55f2`).

The most important lesson was that a passing scenario is not enough to prove
the protocol. The causal gates in S13/S14 had to distinguish M2's atomic
serialization from asynchronous hardware dispatch, and the expected logs
had to be derived from the specification rather than from implementation
output. I also learned that documentation needs the same review discipline as
code: my first Issue #5 documentation patch contained stale citations and
coverage claims, which Lucas caught during PR review and I corrected in
`9bb4651` (AGENT_LOG #24–#25). Next time I would keep the traceability and
review-evidence table updated continuously instead of reconciling it at the
end.
