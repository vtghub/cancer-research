# CLAUDE.md

Guidance for Claude Code sessions working in this repository.

## Token-efficient development via mcp-native-core

This repo's `.mcp.json` registers `mcp-native-core` (a sibling repo, a Rust MCP
server) as a development-time tool. It exposes two tools built to cut tokens spent
reading this codebase:

- **`fast_search`** -- multithreaded regex search that returns only matching lines,
  not whole files. Prefer this over reading a whole file when looking for a symbol,
  pattern, or usage across the codebase.
- **`parse_structure`** -- returns just a file's function/class/struct declarations
  (well under 50 tokens per file) instead of its full content. Prefer this to decide
  whether a file is relevant before reading it in full.

Both tools take the target path as a **per-call parameter** (`root_dir` for
`fast_search`, `file_path` for `parse_structure`) -- always pass this repo's absolute
path explicitly; there is no implicit working directory.

This MCP server is a **development-time aid only**. It is never a runtime dependency
of the cancer research pipeline itself -- nothing in `src/cancer_research` imports or
calls it.

**Setup**: `.mcp.json` points at `mcp-native-core`'s built release binary by absolute
path. That path is environment-specific (it assumes `mcp-native-core` is checked out
as a sibling directory) -- if it's missing/stale in your environment, rebuild with
`cargo build --release` in the `mcp-native-core` checkout and update the path in
`.mcp.json`.

## Project conventions

- Package manager: `uv`. Run `uv sync --extra dev` after cloning, `uv run <cmd>` for
  everything (pytest, ruff, mypy, the CLI).
- Tests must not make live network calls by default (`pytest -m "not live"`, the
  configured default). Add fixtures under `tests/fixtures/` and mock with `respx`
  instead of hitting real APIs.
- New connectors/extractors/scorers/reporters register via a decorator against the
  matching registry in `core/registry.py` (see any existing connector for the
  pattern) -- don't wire new components in by editing `core/pipeline.py`.
- **Update `MEMORY.md`** in the same commit as any change to connectors, scoring
  weights, or architecture -- it's a running dev log, not documentation to write
  once and forget.
- **`src/cancer_research/api/` (web backend)**: routers stay thin -- they call
  `core.builder.build_pipeline()`/`Pipeline.run()` exactly like `cli.py` does,
  never reimplement pipeline logic. Every `Run`-scoped endpoint must filter by
  `current_user` and 404 (not 403) on a run that exists but isn't the caller's --
  that's the multi-user isolation guarantee, and it's covered by
  `tests/api/test_runs.py::test_run_isolation_between_users`; don't weaken it.
  Backend tests use SQLite + `celery_app.conf.task_always_eager=True`
  (`tests/api/conftest.py`) so they never need a real Postgres/Redis -- keep new
  API tests on that same pattern.
- **Always deliver plan documents for download.** When a plan-mode plan is written
  or updated (`/root/.claude/plans/*.md`), send it to the user via `SendUserFile`
  once it's approved (or on request) rather than leaving it only at that path --
  the user wants a local copy every time, not just when they ask.
