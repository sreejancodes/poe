# Summary: poe-multi-harness

## Passed
- Unit tests: `python3 -m unittest discover -s tests -q` → 170 OK (baseline 141; +9 index, +16 report, +4 agent generator).
- Acceptance grep (`CLAUDE_|AskUserQuestion|phase-worker|/poe:poe` in SKILL/GRILLING/INDEXING): every hit on a `Claude:`/`Codex:` line or inside the Claude Logs block.
- Manual e2e (progress/3B-e2e.md), all PASS:
  - Repo B fully in Codex (`$poe plan/split/execute`): fresh `phase-worker` per unit (`agent_type: phase-worker`, `fork_turns: none`), worker rollout copied to `subagents/`, report shows Codex harness + model.
  - Repo A: `$poe grill` + `split` in Codex (Default mode + `--enable default_mode_request_user_input`, dialog shown) → `/poe:poe execute` in Claude; one report shows both harnesses.
  - `$poe index`: greenfield → `AGENTS.md`; existing `CLAUDE.md` index → updated in place, user text kept.

## Changes
- `skills/poe/scripts/poe_index.py`: per-dir index file (block holder → CLAUDE.md → AGENTS.md → new AGENTS.md). Breaking: `write <dir>` (was `<file>`); `changed` key `claude_md` → `index_file`.
- `skills/poe/scripts/poe_report.py`: Codex rollout parsing, harness + model per session, Codex cost unknown.
- `skills/poe/scripts/install_codex_agent.py` (new), `.codex-plugin/plugin.json`, `.agents/plugins/marketplace.json` (new).
- `skills/poe/SKILL.md`, `GRILLING.md`, `INDEXING.md`: harness-neutral + Claude/Codex lines; Codex Logs block.
- `README.md`: Codex install/usage, harness switch; `poe/docs/GLOSSARY.md`: Harness, Index, Area.
- Tests: `tests/test_poe_index.py`, `tests/test_poe_report.py`, `tests/test_install_codex_agent.py`, fixture `tests/fixtures/poe/codex-task/`.

## Found during e2e (fixed)
- Codex Plan mode blocks file writes and forces its own `<proposed_plan>` → grill wrote nothing. Fix: SKILL.md Harness line (Plan mode → tell user to switch to Default, stop) + README (Default mode; dialog via `default_mode_request_user_input`).

## Uncertain
- `default_mode_request_user_input` is an under-development Codex feature; may change/disappear → plain-text fallback.
- Codex tool errors not detected in report (no error flag in rollout); error count always 0 for Codex.
- `cache_write_input_tokens` handling assumed (observed 0).
- Pinned to Codex 0.174.0.
- Claude session cost shows `n/a` in the repo A report (Claude transcript had no cost field; pre-existing behaviour, not changed).

## Left in place (user-approved)
- Codex marketplace `poe-tools` + plugin `poe@poe-tools`; plugin cache skills synced from working tree after the Plan-mode fix.
- `~/.codex/agents/phase-worker.toml`.
- `project_doc_fallback_filenames = ["CLAUDE.md"]` prepended to `~/.codex/config.toml`; original at `/private/tmp/claude-1128299617/s/217921170067/scratchpad/config.toml.bak` (scratchpad; may be cleared).
- Scratch e2e repos: `/private/tmp/claude-1128299617/s/217921170067/scratchpad/e2e/`.

## Blockers
- None. Nothing committed.

## Files
- `poe/poe-multi-harness/status.md`, `progress/*.md`, `codex-facts.md`, `report.html`.
