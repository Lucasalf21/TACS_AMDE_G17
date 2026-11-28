# Design-conformance reviews

One file per review of a decision function against its state machine
(SPEC.md, section 3.3), produced with the `review-state-machine` skill and
checked by a member. Name: `YYYY-MM-DD_<machine>_<short-id>.md`
(e.g. `2026-12-03_M1_end-controller.md`).

Each review records: the commit reviewed, the transition table (OK / difference),
the ignored events per state, the verdict, and what was done about it.
These files are the evidence for TEST.md criterion 3 (design conformance).
