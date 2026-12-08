# Phase 1: Codex facts + index target file

Depends on: nothing. Units 1A and 1B run in parallel (no shared files).

Common inputs (all units): `poe/poe-multi-harness/plan.md`, `poe/docs/GLOSSARY.md`, `poe/docs/adr/0001-native-index-mode.md`, `poe/docs/adr/0002-index-file-per-dir.md`.
Baseline: `python3 -m unittest discover -s tests -q` → 141 pass. Never `pytest`.

## 1A: Codex facts (read-only research)

- Goal: pin the Codex 0.174.0 facts the plan leaves open, so later units don't guess. Output one facts file.
- Inputs: plan.md Assumptions + Risks; installed `codex` (`~/.local/bin/codex`, `codex --help`, `codex <sub> --help`); `~/.codex/` (config.toml, sessions/, plugins/, skills/, version.json); `~/.codex/packages` / vendored docs if any; Codex docs on the web if local sources don't settle a fact.
- Facts to settle (each with source: command output, file path, or URL):
  1. Custom agent TOML: file location, required/optional keys (name, description, `developer_instructions`, model, etc.), how `spawn_agent` `agent_type` maps to it.
  2. Plugin: `.codex-plugin/plugin.json` keys; whether a marketplace entry is needed for local install, its file path + format; install command.
  3. How a running Codex session learns its own session id (env var, `session_index.jsonl`, newest rollout matching cwd, …). Pick the most reliable method.
  4. Rollout schema: record types (`session_meta`, `response_item` subtypes: message, reasoning, function_call, function_call_output, …; `event_msg` incl. token_count; `turn_context` with model). Fields for timestamp, role, text, tool name/args/output, token usage, model.
  5. Subagent rollouts: where `spawn_agent` children are written, and how to link child → parent (field in child `session_meta`, e.g. parent/forked-from/source id).
  6. Question/user-input tool name in Codex (and in which modes it exists).
  7. Feature flag needed for `spawn_agent` in 0.174.0 (`multi_agent` / `multi_agent_v2` / other) and config syntax.
  8. Whether Codex expands any variables in SKILL.md (expected: no) and how a skill locates its own dir.
  9. `project_doc_fallback_filenames` config syntax.
- Also write: a minimal **synthetic** example of each relevant rollout record type (one JSON line each, invented values) for 1B/2A fixtures. Never copy real content, ids, account fields, or base instructions.
- Files it may change: `poe/poe-multi-harness/codex-facts.md` (create), `progress/1A-codex-facts.md`.
- Non-goals: no code or skill edits; no writes to `~/.codex`; no running Codex sessions that cost tokens unless a fact cannot be settled otherwise (then one tiny `codex exec` run in a scratch dir, noted).
- Verification: every fact 1–9 present with source, or marked `UNKNOWN: <what was tried>`; `grep -iE "account|email|@" codex-facts.md` shows no real user data.
- Done when: facts file complete as above; progress notes `done`.
- Progress notes: `poe/poe-multi-harness/progress/1A-codex-facts.md`.

## 1B: Index target file per dir (`poe_index.py`)

- Goal: plan Approach step 6. Per dir: file holding `poe:index` block → else existing `CLAUDE.md` → else existing `AGENTS.md` → else create `AGENTS.md`. Both files, no block → `CLAUDE.md`. Greenfield-ignore and orphan-block detection cover both names.
- Inputs: `skills/poe/scripts/poe_index.py`, `tests/test_poe_index.py`, `tests/fixtures/index/`, `skills/poe/INDEXING.md` (read only, to see how the script is called).
- Files it may change: `skills/poe/scripts/poe_index.py`, `tests/test_poe_index.py`, `tests/fixtures/index/**` (new fixtures only, no edits to existing ones unless a test needs it), `progress/1B-index-target.md`.
- Non-goals: no INDEXING.md/SKILL.md edits (2C does that); no migration of existing blocks; no change to block format or CLI flags beyond what target selection needs; no edits to user text outside the marker block.
- Tests to add: the 4 selection cases + both-files-no-block case + block-in-AGENTS.md-beside-CLAUDE.md case; greenfield-ignore and orphan detection for `AGENTS.md`.
- Verification: `python3 -m unittest discover -s tests -q` → all pass (141 + new).
- Done when: tests pass; output of the script's `write` names the file it wrote per dir; progress notes `done` with the exact CLI/output changes 2C must document.
- Progress notes: `poe/poe-multi-harness/progress/1B-index-target.md`.
