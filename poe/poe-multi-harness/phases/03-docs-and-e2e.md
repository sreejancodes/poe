# Phase 3: README + end-to-end validation

Depends on: Phase 2 (all units). 3A then 3B (3B follows the README as a user would).

Common inputs: `poe/poe-multi-harness/plan.md`, `poe/poe-multi-harness/codex-facts.md`, progress notes `progress/1B-*.md`, `progress/2A-*.md`, `progress/2B-*.md`, `progress/2C-*.md`, `poe/docs/GLOSSARY.md`, `poe/docs/adr/0002-index-file-per-dir.md`.

## 3A: README for Codex

- Goal: plan Approach step 7. Codex install (plugin install per codex-facts; `python3 skills/poe/scripts/install_codex_agent.py`, re-run after plugin updates; `spawn_agent` feature flag; `project_doc_fallback_filenames = ["CLAUDE.md"]`), `$poe` usage, harness-switch example (grill/plan in Codex → split/execute in Claude), index writes `AGENTS.md` by default, pinned Codex version 0.174.0.
- Inputs: `README.md`, progress notes above.
- Files it may change: `README.md`, `progress/3A-readme.md`.
- Non-goals: no rewrite of Claude sections beyond neutral wording where now wrong; keep additions short.
- Verification: every command in the new README text exists/works (`--help` or dry run, not writing to real `~/.codex`); `python3 -m unittest discover -s tests -q` → all pass.
- Done when: README updated; progress notes `done`.
- Progress notes: `poe/poe-multi-harness/progress/3A-readme.md`.

## 3B: Manual e2e in both harnesses (user-assisted)

- Goal: plan acceptance criteria 3–4. Orchestrator-led with the user: interactive steps (`$poe grill`, Claude `/poe:poe execute`) need the user's sessions. Worker prepares + checks; orchestrator asks the user to run the interactive steps.
- Steps:
  1. Scratch repos under `mktemp -d` (never inside this repo): repo A (small task), repo B (second small task), greenfield fixture, repo with index in `CLAUDE.md`.
  2. **Ask user before** installing the plugin into Codex and running `install_codex_agent.py` (writes `~/.codex/agents/phase-worker.toml`) and before any `~/.codex/config.toml` change.
  3. Repo A: `$poe grill` → `plan.md`; `$poe split`; then `/poe:poe execute` in Claude finishes it.
  4. Repo B: `$poe execute` spawns a fresh `phase-worker` subagent per unit (check rollouts: one child per unit, not forked).
  5. Logs from both harnesses in `poe/<slug>/logs/`; `report.html` renders both sessions with harness + model.
  6. `$poe index` on greenfield → `AGENTS.md`; on repo with `CLAUDE.md` index → that file updated.
- Files it may change: scratch dirs only; `progress/3B-e2e.md`. Bugs found → recorded in notes, not fixed here; orchestrator issues scoped fix units.
- Verification: each step's observed result (paths, file listing, grep output) in progress notes; failures recorded verbatim.
- Done when: all 6 steps observed passing, or failures recorded and fix units listed.
- Progress notes: `poe/poe-multi-harness/progress/3B-e2e.md`.
