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

## What we would improve

<!--
One bullet per problem above, each a concrete change we would make next time,
e.g. "PRs and reviews from the first commit", "a test that the checker
finds at least one line of each kind", "a scenario with a message in flight
at every fault", "assign and rotate roles explicitly at kickoff".
-->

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
