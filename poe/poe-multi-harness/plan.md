# poe on multiple harnesses (Claude Code, Codex CLI)

## Objective
Run every poe mode in Codex CLI as well as Claude Code, so one task can move between them per mode (e.g. grill/plan in Codex, split/execute/resume in Claude) with no manual conversion. See `poe/docs/GLOSSARY.md` (Harness) and ADR `poe/docs/adr/0002-index-file-per-dir.md`.

## Scope
- In: shared `skills/poe/SKILL.md` (+ `GRILLING.md`, `INDEXING.md`) worded for both harnesses; `.codex-plugin/plugin.json` (+ Codex marketplace entry if Codex needs one); Codex `phase-worker` custom agent generated from `agents/phase-worker.md`; Codex log copy; `poe_report.py` parsing Codex rollouts; `poe_index.py` choosing `AGENTS.md`/`CLAUDE.md` per dir; README install + usage for Codex; tests.
- Out: OpenCode; sending single units to another CLI; changes to `poe_results.py` (harness-independent); migrating existing `CLAUDE.md` index blocks.

## Assumptions
- Codex 0.174.0 (installed): skills = same SKILL.md format; plugins = `.codex-plugin/plugin.json` with `"skills": "./skills/"`; subagents via `spawn_agent` (`agent_type`, `fork_context`); custom agents in `~/.codex/agents/` (TOML, `developer_instructions`); sessions in `~/.codex/sessions/YYYY/MM/DD/rollout-<ts>-<id>.jsonl` (`session_meta` first line holds id, cwd, cli_version). Exact TOML keys, marketplace format, and how a Codex session learns its own id are looked up during implementation, not guessed.
- Codex does not substitute `${CLAUDE_SKILL_DIR}` / `${CLAUDE_SESSION_ID}`. SKILL.md must say how to resolve them in Codex (skill dir = dir of this SKILL.md; session id = per lookup above).
- Question dialog: `AskUserQuestion` in Claude; Codex's user-input tool if present in the current mode, else the existing plain-text fallback in GRILLING.md.
- Dir with both `CLAUDE.md` and `AGENTS.md` and no `poe:index` block yet → write into `CLAUDE.md`.
- Claude behaviour stays as it is today: no regressions in existing tests or Claude flows.
- Tests: `python3 -m unittest discover -s tests -q` (141 pass today; `pytest` trips on a fixture, not used).

## Approach
1. **Skill text** (`SKILL.md`, `GRILLING.md`, `INDEXING.md`): replace Claude-only references with harness-neutral wording plus short "Claude: … / Codex: …" lines where behaviour differs: skill-dir and session-id resolution, question tool, worker dispatch (Claude `poe:phase-worker`; Codex `spawn_agent` with `agent_type` `phase-worker`, never `fork_context`), `Next:` block syntax (Claude `/poe:poe <mode> <path>`, Codex `$poe <mode> <path>`, current harness only), Logs section (one block per harness). Keep it short: no new modes, no option flags.
2. **Codex plugin**: add `.codex-plugin/plugin.json` pointing at `./skills/`; marketplace entry only if Codex install requires it.
3. **Codex worker**: stdlib script (e.g. `scripts/install_codex_agent.py`) reads `agents/phase-worker.md` (frontmatter name/description + body) and writes `~/.codex/agents/phase-worker.toml`. Overwrite on re-run; print path. Body is the single source of worker rules.
4. **Codex logs**: Codex branch of the Logs section copies the orchestrator rollout and its subagent rollouts into `poe/<slug>/logs/<session-id>/`, laid out so `poe_report.py` can find them (main + `subagents/`).
5. **Report**: `poe_report.py` detects transcript format per file (Claude vs Codex rollout) and maps Codex records (messages, reasoning, tool calls/outputs, token counts) onto the existing step model; each session header shows harness + model. Codex cost shown as unknown unless the rollout states it.
6. **Index**: `poe_index.py` picks the target file per dir: file holding the `poe:index` block → else existing `CLAUDE.md` → else existing `AGENTS.md` → else create `AGENTS.md`. Greenfield-ignore and orphan-block detection cover both names. INDEXING.md + SKILL.md updated to match.
7. **README**: Codex install (plugin + agent script + `project_doc_fallback_filenames = ["CLAUDE.md"]`), `$poe` usage, harness-switch example.

## Acceptance criteria
- `python3 -m unittest discover -s tests -q` passes, including new tests for: Codex rollout parsing in report (fixture from a small synthetic rollout, no real user data), index target-file selection (4 cases above + both-files case), TOML generation (valid TOML via `tomllib`, body matches `.md`).
- No Claude-only reference left unqualified in SKILL.md/GRILLING.md/INDEXING.md (`grep -n "CLAUDE_\|AskUserQuestion\|phase-worker\|/poe:poe"` hits only Claude-labelled lines).
- Manual e2e in Codex on a scratch repo: `$poe grill` → `plan.md`; `$poe split`; then `/poe:poe execute` in Claude finishes the task; and `$poe execute` on a second small task spawns a fresh `phase-worker` subagent per unit. Logs from both harnesses present; `report.html` renders both.
- `$poe index` on a greenfield fixture creates `AGENTS.md`; on a repo with an index in `CLAUDE.md` updates that file.

## Risks
- Codex internals (agent TOML keys, rollout schema, subagent rollout location, session-id discovery) are undocumented or change between versions → pin to 0.174.0 facts, parse defensively (skip unknown records, count them as skipped like Claude parsing), note version in README.
- Shared SKILL.md grows with per-harness lines → keep each difference to one line; reject anything not needed for a decision above.
- Codex subagent feature flags (`multi_agent` deprecated, `multi_agent_v2` off) may change → README states required flag; SKILL.md falls back to sequential in-session units only if `spawn_agent` is missing, and says so in the reply.
- Real Codex rollouts hold account ids and base instructions → test fixtures synthetic only; report shows no `session_meta` account fields.

## Validation
- Unit tests as above.
- Manual e2e runs in both harnesses (acceptance criteria); results recorded in the task's progress notes.

## Decisions
- Switch harness per mode only (e.g. grill/plan in Codex, split/execute/resume in Claude); state carried by `poe/<slug>/` files. No per-unit dispatch to another CLI: too much machinery (auth, sandbox, log collection) for the need.
- One harness-neutral `skills/poe/SKILL.md` in this repo for all harnesses. Add `.codex-plugin/plugin.json` beside `.claude-plugin/`; Harness-specific features (question dialog, named worker agent) worded as "if the harness has X, else Y". No per-harness copies or build step: avoids drift.
- Harnesses in scope: Claude Code and Codex CLI only. OpenCode out of scope for now (user does not use it yet).
- Codex `execute`/`resume`/`analyse` must spawn fresh subagents per work unit, as in Claude (no inline-only fallback as the normal path).
- Codex worker = custom agent `phase-worker` installed in `~/.codex/agents/`, spawned fresh (never `fork_context`). Chosen over "default agent told to read a rules file": rules baked into the agent like Claude's.
- Codex logs: copy orchestrator + worker rollouts (`~/.codex/sessions/.../rollout-*.jsonl`) into `logs/`; extend `poe_report.py` to parse them so one report shows Claude and Codex sessions, each labelled with harness + model.
- Index target: new index blocks go to `AGENTS.md` by default; where a `poe:index` block already lives in `CLAUDE.md`, keep updating it there (Codex reads it via `project_doc_fallback_filenames = ["CLAUDE.md"]`, documented in install steps). Fact: Claude Code 2.1.339 loads `AGENTS.md` by default only where the dir has no `CLAUDE.md` (setting `agents_md_mode`).
- Index file per dir: write into the file the dir already has (the one holding the `poe:index` block, else existing `CLAUDE.md` or `AGENTS.md`); create `AGENTS.md` only when neither exists. Claude always sees the block; Codex sees `CLAUDE.md` via the fallback setting. No edits to user files outside the marker block.
- Worker rules single source = `agents/phase-worker.md`. A small stdlib script generates `~/.codex/agents/phase-worker.toml` from it; re-run after plugin updates. No hand-kept TOML copy.
- `Next:` block shows only the current harness's syntax (Claude `/poe:poe …`, Codex `$poe …`); user translates when switching. Tidier replies.
