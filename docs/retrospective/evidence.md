# Evidence for RETROSPECTIVE.md (issue #7)

> Fact sheet compiled by an agent (Claude Code, Claude Opus 5.5) from
> `AGENT_LOG.md`, `docs/reviews/`, the git history and PRs #8–#13, on
> 2026-12-09. It is **not** the retrospective: [RETROSPECTIVE.md](../../RETROSPECTIVE.md)
> is written by the students ("Reports are written by you, short and
> personal", assignment §7). Entry numbers (#n) refer to `AGENT_LOG.md`;
> PR numbers to GitHub.
Required sections (assignment §5): what worked, what did not, what we would
improve, people/agent collaboration, the agent's mistakes and how they were
caught, one personal reflection per student. Keep it short.

## What worked — candidate examples
- Independent oracles: expected logs drafted by sessions that had not seen the
  code (`derive-expected-log`) found real gaps:
  - S4's oracle showed S4 never reaches T2, though TEST.md claimed it did
    (AGENT_LOG #9) → S10 added for T2 on its own (#11).
  - S15's oracle found that SPEC did not guarantee P4's lower bound from E's own
    green (T24 started MAX_GREEN at the grant) (#21) → issue #3, fixed in
    `6e2b6fa` (#23, PR #11).
- `REPEAT=10` on S4 exposed a test-environment bug (9/10 runs failed: entry
  times drifted ~1100 ms after 20 cars) (#10).
- Writing S11 exposed that the fake hardware let cars overtake a stuck car, and
  that T25/T26 left the other cars' cross deadlines running in Alarm (#10, #11).
- Pure decision functions + `review-state-machine` reports in `docs/reviews/`:
  Margarida's review caught M1's wildcard `LightApplied` guards (T3b/T8a/T8b)
  (#18, #19, PR #10).
- Controlled delivery reproduced the outstanding-grant race 10/10 in both orders
  (#15, `docs/reviews/issue-1-baseline-repro.md`, PR #8).

## What did not work — candidate examples
- The outstanding-grant race (issue #1) got past S1–S11 and every review: no
  scenario put a grant in flight at the moment of a violation. Found by audit,
  not by a test; needed a protocol redesign (PRs #8–#10).
- After PR #10 changed the log format, the whole-log P1/P2/P6/P7 checks matched
  **no line** and passed vacuously on main; seen by counting line kinds (#22).
  A checker that finds nothing looked the same as a checker that passes.
- Process: entries 1–14 and the v1 baseline went straight to main by one person
  without PRs; roles and rotation were only recorded at the end (issue #6).
  PR #8 merged by its author without a GitHub review.
- Python timing: P4's lower bound held only through scheduling delay
  (30 002–30 052 ms) until the epoch fix (#21, #23).
- Big oracles for races: S5's expected log is 1475 lines because tracecheck
  only has whole-log `or` (#9).
- Margarida's #17: full pytest/ruff/mypy not available locally at first
  (no Python 3.12 tooling).

## Collaboration people / agents
- Tools used: Claude Code / Opus 5.5 (Rui), Codex+Orca / Gemini, Antigravity CLI /
  Gemini (Lucas), OpenCode / GPT-5.6 (Margarida) — see AGENT_LOG "Tool" column.
- Roles + rotation 2026-12-05: GUIDELINES.md "Roles" and "Contribution and
  peer-review history" (PR #13).
- Agent proposed, we decided: e.g. #1 (our idea to move SPEC/TEST into docs/
  dropped after the agent cited the required layout), #2 (our adaptive
  CROSS_TIMEOUT dropped: breaks P5 checkability), #14 (P6 made a safety
  property — our decision).
- Peer review of agent output: PR #12 changes requested by Lucas (hallucinated
  S15 citation, broken log columns, stale v1 notes) → `9bb4651` (#24, #25).

## The agent's mistakes and how they were caught (✗ summary in AGENT_LOG.md)
| Who | Mistake | Caught by |
|---|---|---|
| Rui | invented time values with no source (#2) | asking where they came from |
| Rui | unimplemented transitions reported as review findings (#4) | reading the draft entry |
| Rui | module-level mutable list + quoted aliases in tests (#23) | code review vs AGENTS.md "Forbidden" |
| Lucas | physical-actuation claim in the repro (#15, `cd1656c`) | checking the harness |
| Lucas | fresh-arrival S14 instead of pending grant (#15, `24f05f0`) | comparing with issue #1 |
| Lucas | PR #12 hallucinated citations etc. (#25) | PR review against the tree |
| Margarida | S13/S14 atomicity/order wording (#16, `aa20ca0`) | line-by-line vs SPEC §2.2/3.1/3.3 |
| Margarida | M1 wildcard `LightApplied` guards (#18/#19, `6ba55f2`) | `review-state-machine` |
| Margarida | PR #12 first draft (#24) | peer review |

## Personal reflection prompts (each: a decision you made, how you verified it, what you'd do differently)
Rui — possible decisions to write about (pick one, in your own words):
- P4 timer epoch "option a" (start MAX_GREEN once the lines P4 counts from are
  logged), verified with clock-jumping thread tests, no sleeps (#23, PR #11).
- Making P6 a safety property and counting red-runners in P2 (#14).
- S10 as a new scenario instead of changing S4's reviewed log (#11).
- Things to do differently: PRs + reviews from day 1 instead of committing the
  baseline directly; a "checker finds something" test so a format change can't
  make checks vacuous (#22); a scenario with a grant in flight earlier (#1).
Lucas, Margarida — their own.

## Finishing steps
1. Work on branch `issue-7-retrospective`.
2. Write the shared sections together; each student writes their own reflection.
3. Link AGENT_LOG entries / PRs; remove the `<!-- … -->` guidance comments.
4. PR "Closes #7", reviewed by another member, CI green, merge (deadline Dec 9).
