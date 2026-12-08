# 3A: README for Codex
Status: done
## Done
- Read brief 3A, codex-facts, progress 1B/2A/2B/2C, README.
- README edits (README.md only):
  - Title/intro: Claude Code and Codex; requirement line adds Codex CLI 0.174.0 (tested).
  - New `### Codex` under Installation: marketplace add (owner/repo or local clone), `codex plugin add poe@poe-tools`, `install_codex_agent.py` (+ `--dest`, re-run after updates), no flag needed in 0.174 / `multi_agent_v2` to force, `project_doc_fallback_filenames = ["CLAUDE.md"]` top-level, update/remove commands.
  - Usage: `$poe` note; grill dialog Codex Plan-mode-only note; execute Codex `phase-worker` not forked; index bullet AGENTS.md default.
  - New `### Switching harness` (grill/split in Codex -> execute in Claude; logs + report harness/model).
  - Index section: index file selection rule bullet; root/area wording neutral; off-limits; Loading bullet (Codex reads AGENTS.md + fallback; `@AGENTS.md` CLAUDE.md shim for Claude).
  - Files: "session was started", logs line covers Codex rollouts, Codex cost unknown, index files wording; Analysis figure-paths wording.
  - Context settings: one line, Codex has no autoCompactWindow equivalent.
  - Repo layout: .codex-plugin/plugin.json, .agents/plugins/marketplace.json, install_codex_agent.py. References: Codex plugins doc.
- No `write <dir>` change: README does not document poe_index CLI.
## Verification
- `codex --version` -> codex-cli 0.174.0.
- `--help` OK for: `codex plugin marketplace add|upgrade|remove`, `codex plugin add|remove`, `codex --enable` exists.
- `install_codex_agent.py --help` OK; `--dest <scratchpad mktemp>` wrote phase-worker.toml there. Real ~/.codex untouched.
- `python3 -m unittest discover -s tests -q` -> Ran 170, OK.
## Unverified (for 3B)
- `codex plugin marketplace add sreejancodes/poe` with `path: "./"` (2B caveat); whether `codex plugin add` after `marketplace upgrade` reinstalls updated plugin.
- Whether Claude Code loads AGENTS.md natively (README hedged: "Where Claude Code does not load...").
## Next
- none (3B e2e)
