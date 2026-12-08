# Issue #5 specification and test-plan review

## Scope

This review covers the final `SPEC.md`, `TEST.md`, the scenario expected-log
headers and the recorded M1/M2 and oracle reviews after PR #11.

The review checks:

- that the protocol and timing properties agree with the implemented M1/M2
  state machines;
- that S1–S15 are named consistently and their traceability claims match the
  scenarios;
- that every expected log was derived from the specification and has review
  evidence; and
- that safety properties checked over every whole log are distinguished from
  properties specifically challenged by a scenario.

No controller code or expected-log line was changed for Issue #5.

## Expected-log review outcome

| Scenarios | Review evidence | Outcome |
|---|---|---|
| S1–S3 | migrated oracle review in `AGENT_LOG.md` entry 19; final M1/M2 review `docs/reviews/2026-12-07_M1-M2_issue-2.md`; earlier transition reports in `docs/reviews/2026-12-04_*` | approved; normal crossing, platoon and queued request paths agree with T1–T23 |
| S4–S6 | migrated oracle review in entry 19; final M1/M2 review `docs/reviews/2026-12-07_M1-M2_issue-2.md`; repeated execution in entries 9–10 and 19 | approved; MAX_GREEN handover, race alternatives and timeout alarm agree with P4/P5 |
| S7–S9 | migrated oracle review in entry 19; final M1/M2 review `docs/reviews/2026-12-07_M1-M2_issue-2.md`; repeated execution in entries 12–13 and 19 | approved; reported/unreported red entries, stall and revoke paths agree with T16–T26 |
| S10–S11 | migrated oracle review in entry 19; final M1/M2 review `docs/reviews/2026-12-07_M1-M2_issue-2.md`; regression reviews in entries 11–14 | approved; T2 and clearing every cross deadline on alarm are represented |
| S12 | `docs/reviews/2026-12-06_oracle-S12.md`, `docs/reviews/issue-1-oracles/s12_grant_control.expected.txt`, and entry 19's final implementation/oracle validation | approved; the complete expected log and timing anchors agree with T12–T24 |
| S13–S14 | `docs/reviews/2026-12-06_oracle-S13.md`, `docs/reviews/2026-12-06_oracle-S14.md`, and bounded tests in `tests/test_issue2_protocol.py` | approved; pre- and post-siren `RequestGreen` messages are received in Alarm and ignored |
| S15 | `scenarios/s15_granted_with_other_queued.expected.txt`, `AGENT_LOG.md` entries 21–23, and 10/10 repeated validation after PR #11 | approved; T24 grants east with west queued and P4 is measured from east's own green |

S5 explicitly permits both coordinator request orders. S15 explicitly permits
the documented race alternatives at the revoke/renewal boundary. The timing
bounds in the expected logs use the named values from `SPEC.md`; `SLACK` is
not used as a protocol guarantee.

## Protocol and coverage review

The final documents agree on the following boundaries:

1. M2 owns modeled lights, occupancy, grants, revocation and the alarm latch.
2. `Granted` permits M1 to send `RequestGreen`; it does not itself turn a
   light green.
3. T17/T18 apply modeled red before releasing the holder; T16 retains the
   closing holder until M1 reconciles.
4. T25/T26 clear every cross deadline and stop `MAX_GREEN` in the same
   modeled transition.
5. P1, P2, P6 and P7 are checked over every complete projected log, while the
   scenario matrix marks only scenarios that specifically challenge a
   property.
6. P4's epoch is taken after the lines it measures are logged. P5 deliberately
   uses M2's entry-observation epoch, as stated in the specification.

Defensive or interleaving-dependent transitions are identified as such rather
than being falsely claimed as deterministic scenario coverage. Their behavior
is covered by the decision-function review and targeted protocol/log-check
tests.

## Final outcome

The grouped rows above record the reviewer and outcome for each expected log
S1–S15. The specification and test plan are internally consistent with the final
Issue #2 and Issue #3 implementation. The final M1/M2 implementation revision
is commit `6ba55f2`, merged into `main` by PR #10 and subsequently validated
by PR #11. The former draft/pending-review wording was stale and is removed
from the canonical documents. A second team member should check this report
and approve the documentation PR before Issue #5 is closed.

**Reviewer:** Margarida Fonseca
**Date:** 2026-12-08
