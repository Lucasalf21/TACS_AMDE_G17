## What and why

<!-- One or two sentences. -->

**Ids served:** <!-- e.g. S3; implements T4–T6; verifies P2 -->

## Type

- [ ] Specification (SPEC.md / TEST.md / AGENTS.md) – needs review by another member
- [ ] Scenario + expected log (test first, step 1 – must fail)
- [ ] Implementation (step 2 – expected logs unchanged)
- [ ] Refactor (step 3 – all scenarios still pass)
- [ ] Tooling / docs

## Agent use

- Tool / model / skill:
- Agent log entry: AGENT_LOG.md #<!-- n -->

## Review checklist (reviewer)

- [ ] Expected logs were not edited to make a test pass, and were written from the spec (not from output)
- [ ] Decision functions match their state machine (SPEC.md 3.3), including ignored events
- [ ] Timing edge cases (`<` vs `<=`, events less than the margin apart)
- [ ] Every timer is cancelled or replaced when its state is left
- [ ] Bounded queues only (`queue.Queue(maxsize=...)`), `get`/`put` with a timeout
- [ ] No shared state beyond the event log and the run context
- [ ] No bare `except:` / swallowed exceptions
- [ ] `# Implements:` / `# Verifies:` tags present and correct
- [ ] CI green: pytest, ruff, mypy
