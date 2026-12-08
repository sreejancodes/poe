# 3B e2e: done

Run by orchestrator (user approved ~/.codex writes). Scratch root: `/private/tmp/claude-1128299617/s/217921170067/scratchpad/e2e` (repoA, repoB, green, claudeidx).

## Done so far
- Setup:
  - `~/.codex/config.toml` backed up to scratchpad `config.toml.bak`; `project_doc_fallback_filenames = ["CLAUDE.md"]` prepended (top-level).
  - `codex plugin marketplace add <repo>` → marketplace `poe-tools` OK (`path: "./"` accepted).
  - `codex plugin add poe@poe-tools` → cache `~/.codex/plugins/cache/poe-tools/poe/0.1.0` (copy of whole repo incl. working-tree skills; matches `skills/`).
  - `install_codex_agent.py` → `~/.codex/agents/phase-worker.toml`.
- Step 4 (repo B, `codex exec` ×3: `$poe plan …`, `$poe split`, `$poe execute`): PASS.
  - plan.md, phases/01, status, progress, summary, report.html written; `Next:` blocks used `$poe` syntax.
  - Execute spawned 1 worker for 1 unit: `spawn_agent {task_name: text_counts, agent_type: phase-worker, fork_turns: none}`.
  - Child session_meta: `source.subagent.thread_spawn.{parent_thread_id, depth, agent_path, agent_nickname, agent_role: "phase-worker"}`, snake_case (casing fact confirmed); no forked_from.
  - Logs: 3 session dirs; execute session has `subagents/agent-<child id>.jsonl`.
  - report.html: each session `harness: Codex CLI · model: gpt-6.2-sol`; execute session `workers: 1`; worker linked to spawn call; cost `unknown`; no base_instructions/account fields.
  - repoB unittest: 3 tests OK.
- Step 6 index:
  - green (greenfield): `$poe index` → asked purpose + run/test command (greenfield flow; resumed twice via `codex exec … resume <id>`) → created `AGENTS.md` with poe block. PASS.
  - claudeidx (block in CLAUDE.md): first run, no code change → "up to date" (correct). After committing `ops.py` → block in `CLAUDE.md` rewritten, user text outside block kept, no AGENTS.md created. PASS.

## Files changed or produced
- Scratch dirs only; `~/.codex/config.toml`, `~/.codex/agents/phase-worker.toml`, Codex plugin/marketplace install.

## Tests run and observed results
- See above.

## Decisions and assumptions
- Non-interactive steps run via `codex exec -s workspace-write`; interactive grill (step 3) left to user.

- Step 3 (repo A, user): first try in Codex Plan mode FAILED: Plan mode forbids file writes and its developer instructions force a `<proposed_plan>` → no `poe/`, no split. Fix (orchestrator): SKILL.md Harness — Codex Plan mode → poe tells user to switch to Default and stops; dialog via `codex --enable default_mode_request_user_input`; README same; synced skills into `~/.codex/plugins/cache/poe-tools/poe/0.1.0/skills/`. Retry in Default mode + flag: dialog appeared, plan.md + split written, `/poe:poe execute` in Claude finished. PASS.
- Step 5 (repo A `poe/sentence-count`): logs hold 1 Codex session + 1 Claude session (with 1 worker + meta.json); report.html shows `harness: Codex CLI · model: gpt-6.2-sol` and `harness: Claude Code · model: claude-opus-5-5`; no account/base-instruction fields; repo A unittest OK. PASS.

## Next step / remaining work
- None. Left in place (user-approved): Codex plugin + marketplace install, `~/.codex/agents/phase-worker.toml`, fallback line in `~/.codex/config.toml` (backup in scratchpad).
