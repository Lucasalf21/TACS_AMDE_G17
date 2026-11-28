# Copilot instructions

The project rules are in [`AGENTS.md`](../AGENTS.md) at the repository root:
read it, then `SPEC.md` and `TEST.md`, before any task.

Short version: Python 3.12, standard library only; active objects with one
bounded inbox each; pure decision functions; test first, one scenario at a
time; never edit an expected log to make a test pass; cite ids
(`# Implements:` / `# Verifies:`); run
`ruff check . && ruff format --check . && mypy && pytest` before finishing.
