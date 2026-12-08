# Phase 2: Codex support (report, plugin + worker, skill text)

Depends on: Phase 1 (1A facts for all units; 1B for 2C). Units 2A, 2B, 2C run in parallel (no shared files).

Common inputs (all units): `poe/poe-multi-harness/plan.md`, `poe/poe-multi-harness/codex-facts.md`, `poe/docs/GLOSSARY.md`, `poe/docs/adr/0002-index-file-per-dir.md`.
Fixed log layout (2A parses it, 2C's Logs section writes it), same for both harnesses:
```
poe/<slug>/logs/<session-id>/<session-id>.jsonl          orchestrator transcript/rollout
poe/<slug>/logs/<session-id>/subagents/agent-<id>.jsonl   worker transcripts/rollouts
```
Codex rollouts are copied under these names (renamed from `rollout-*.jsonl`). Claude layout unchanged.
Tests: `python3 -m unittest discover -s tests -q`. Never `pytest`.

## 2A: Report parses Codex rollouts (`poe_report.py`)

- Goal: plan Approach step 5. Detect format per file (Claude vs Codex rollout); map Codex records (messages, reasoning, tool calls/outputs, token counts) onto the existing step model; each session header shows harness + model; Codex cost = unknown unless rollout states it; unknown records skipped and counted like Claude parsing; no `session_meta` account/instruction fields rendered.
- Inputs: `skills/poe/scripts/poe_report.py`, `tests/test_poe_report.py`, `tests/fixtures/poe/sample-task/`, codex-facts.md (schema + synthetic records).
- Files it may change: `skills/poe/scripts/poe_report.py`, `tests/test_poe_report.py`, `tests/fixtures/poe/**` (new synthetic Codex session dir; may add to sample-task or a new fixture task), `progress/2A-report-codex.md`.
- Non-goals: no `poe_results.py` changes; no restyling; no Claude parsing changes beyond adding the harness/model label.
- Tests to add: synthetic Codex rollout (main + one subagent) parsed into steps; token counts; harness + model in header; mixed task (one Claude + one Codex session) renders both; unknown record counted as skipped; account/base-instruction fields absent from HTML.
- Verification: `python3 -m unittest discover -s tests -q` → all pass; `python3 skills/poe/scripts/poe_report.py <fixture task>` writes report.html without error.
- Done when: tests pass; progress notes `done`.
- Progress notes: `poe/poe-multi-harness/progress/2A-report-codex.md`.

## 2B: Codex plugin + phase-worker agent generator

- Goal: plan Approach steps 2–3. `.codex-plugin/plugin.json` pointing at `./skills/` (+ marketplace entry only if codex-facts says install needs it). Stdlib script `skills/poe/scripts/install_codex_agent.py`: reads `agents/phase-worker.md` (frontmatter name/description + body), writes `~/.codex/agents/phase-worker.toml` (keys per codex-facts), overwrites on re-run, prints path. `--dest DIR` arg only so tests write to a temp dir (default `~/.codex/agents`).
- Inputs: `agents/phase-worker.md`, `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, codex-facts.md (facts 1, 2).
- Files it may change: `.codex-plugin/plugin.json` (create), Codex marketplace file only if required (path per codex-facts), `skills/poe/scripts/install_codex_agent.py` (create), `tests/test_install_codex_agent.py` (create), `progress/2B-codex-plugin-agent.md`.
- Non-goals: do not edit `agents/phase-worker.md` content or `.claude-plugin/*`; do not write to the real `~/.codex` (tests use temp dir); no README edits (3A).
- Tests to add: output parses with `tomllib`; name/description match frontmatter; `developer_instructions` == md body; re-run overwrites; TOML-special chars (quotes, backslashes, `"""`) in body round-trip.
- Verification: `python3 -m unittest discover -s tests -q` → all pass; `python3 -c "import json;json.load(open('.codex-plugin/plugin.json'))"`.
- Done when: tests pass; progress notes `done` with exact install commands for 3A.
- Progress notes: `poe/poe-multi-harness/progress/2B-codex-plugin-agent.md`.

## 2C: Harness-neutral skill text

- Goal: plan Approach steps 1, 4 and the doc half of 6. Edit `SKILL.md`, `GRILLING.md`, `INDEXING.md`: harness-neutral wording + one-line "Claude: … / Codex: …" where behaviour differs:
  - skill dir + session id resolution (Codex: dir of this SKILL.md; session id per codex-facts fact 3);
  - question tool (Claude `AskUserQuestion`; Codex tool per fact 6; else existing plain-text fallback);
  - worker dispatch (Claude `poe:phase-worker`; Codex `spawn_agent` with `agent_type` `phase-worker`, never `fork_context`; `spawn_agent` missing → sequential in-session units, said in reply);
  - `Next:` blocks: current harness syntax only (Claude `/poe:poe <mode> <path>`, Codex `$poe <mode> <path>`);
  - Logs section: one block per harness; Codex block copies orchestrator rollout + its subagent rollouts (linked per fact 5) into the fixed layout above;
  - index target file per 1B (`AGENTS.md`/`CLAUDE.md`), in INDEXING.md and the SKILL.md `index` mode line; also update GLOSSARY `Index` entry wording (CLAUDE.md → instructions files `CLAUDE.md`/`AGENTS.md`).
- Inputs: `skills/poe/SKILL.md`, `skills/poe/GRILLING.md`, `skills/poe/INDEXING.md`, `agents/phase-worker.md` (read only), codex-facts.md, `progress/1B-index-target.md`.
- Files it may change: `skills/poe/SKILL.md`, `skills/poe/GRILLING.md`, `skills/poe/INDEXING.md`, `poe/docs/GLOSSARY.md` (Index entry only; keep the uncommitted Harness entry), `progress/2C-skill-text.md`.
- Non-goals: no new modes or option flags; no restructuring of unrelated sections; no Claude behaviour change; each harness difference ≤ 1 line; Codex log snippet stays a short shell block (if subagent discovery needs more than ~10 lines, stop and report `blocked` with the reason instead of adding a script).
- Verification:
  - `grep -n "CLAUDE_\|AskUserQuestion\|phase-worker\|/poe:poe" skills/poe/SKILL.md skills/poe/GRILLING.md skills/poe/INDEXING.md` → every hit on a Claude-labelled line (list hits in progress notes).
  - Codex log snippet dry-run: run it against a real local Codex rollout into a scratch dir (`/private/tmp/claude-*/…` scratchpad or `mktemp -d`), check layout matches the fixed layout; delete the scratch copy; never copy into the repo.
  - Claude log snippet unchanged in effect (diff review).
  - `python3 -m unittest discover -s tests -q` → still all pass.
- Done when: above verified; progress notes `done` with grep output.
- Progress notes: `poe/poe-multi-harness/progress/2C-skill-text.md`.
