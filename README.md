# TACS_AMDE_G17 – Single-lane tunnel controller

TACS 2026/27, Assignment II (Agentic MDE for Embedded Controllers), **Group 17,
project 7**: a single-lane tunnel with traffic lights at both ends. Two end
controllers (one thread each) share the lane, one direction at a time, through
a lane coordinator. Python 3.12, standard library only.

Based on the reference architecture of the airlock worked example
(<https://github.com/joaopascoalfariafeup/airlock>).

## Documents

| File | Contents |
|---|---|
| [SPEC.md](SPEC.md) | requirements and design |
| [TEST.md](TEST.md) | test plan, scenarios, test architecture |
| [AGENTS.md](AGENTS.md) | rules for AI agents (Copilot reads it; see also `.github/copilot-instructions.md`) |
| [AGENT_LOG.md](AGENT_LOG.md) | agent log |
| [GUIDELINES.md](GUIDELINES.md) | how the group works, decisions taken, schedule |
| [RETROSPECTIVE.md](RETROSPECTIVE.md) | retrospective (end of project) |
| [docs/assignment/](docs/assignment/) | assignment statement and kickoff slides |
| [docs/reviews/](docs/reviews/) | state machine conformance reviews |
| [docs/retrospective/](docs/retrospective/) | evidence (entries, PRs, commits) for the retrospective |

## Layout

```
src/tunnel/          controller (components, decision functions, fake hardware, run context)
tests/               test driver and the system test that runs every scenario
scenarios/           <name>.txt (inputs) and <name>.expected.txt (expected log)
tracecheck/          log checker provided by the teachers (unchanged)
.github/skills/      agent skills: add-scenario, derive-expected-log, review-state-machine
.github/workflows/   CI: ruff, mypy, pytest on every PR
```

## Setup

```sh
python3.12 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

## Run every check (the one command)

```sh
ruff check . && ruff format --check . && mypy && pytest
```

`pytest` alone also runs ruff and mypy (`tests/test_static_checks.py`), so it is
enough on its own; the chain above just fails faster. It runs every scenario in
`scenarios/` on the real threads, writes each
actual log to `target/scenarios/<name>.actual.txt`, and compares it with its
expected log using `tracecheck`. To repeat every scenario N times (races):
`REPEAT=N pytest`.

To check logs by hand:

```sh
python tracecheck/tracecheck.py --dir scenarios target/scenarios
```
