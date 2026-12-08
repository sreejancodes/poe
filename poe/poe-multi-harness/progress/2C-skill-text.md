# 2C: done

## Done so far
- Read brief, plan, codex-facts, 1B notes, SKILL/GRILLING/INDEXING, GLOSSARY, ADR 0002.
- SKILL.md edited: new `## Harness` section (skill dir, session id, question dialog, `<cmd>` for Next blocks, Codex explicit-subagent line); `<skill-dir>` replaces `${CLAUDE_SKILL_DIR}` in paths; Next blocks use `<cmd>`; Execute step 2 Claude/Codex bullets; Analyse 3/5 neutral; Files logs line; Logs section Claude block (unchanged) + Codex block (10 lines) + unset-var fallback line; index mode line; Constraints instructions files.
- Codex log snippet dry-run done (see Tests).

## Files changed or produced
- skills/poe/SKILL.md (Harness section, `<skill-dir>`/`<cmd>`, Execute step 2, Analyse 3/5, Files logs line, Logs Codex block, index mode line, Constraints)
- skills/poe/GRILLING.md (question dialog line + Claude/Codex line; Finish confirm via dialog)
- skills/poe/INDEXING.md (per 1B: `write <dir>`, index-file selection rule, `index_file`/`file`, orphan rule, `<skill-dir>`, question dialog, worker Claude/Codex lines, templates "(has own <index file name>)", worker brief "Current index file")
- poe/docs/GLOSSARY.md (Index entry only: "instructions files (`CLAUDE.md` or `AGENTS.md`, one per dir)"; Harness entry kept)

## Tests run and observed results
- Codex snippet (10 lines) extracted from SKILL.md, dest rewritten to mktemp dir in scratchpad:
  - real rollout 01a25205-… with bash/zsh/sh: rc 0; layout `logs/<id>/<id>.jsonl` + empty `subagents/`; `cmp` identical to source. No real rollout has subagent children (all 14 local rollouts `source: "vscode"`).
  - synthetic HOME (scratch) with main + child snake_case (`subagent.thread_spawn.parent_thread_id`) + child camelCase (`parentThreadId": "`) + unrelated child: both matching children copied as `subagents/agent-<uuid>.jsonl`, unrelated skipped. rc 0.
  - CODEX_THREAD_ID empty → `id: no rollout found`, rc 1, nothing created.
  - scratch dirs deleted; nothing copied into repo.
- Claude Logs block: diff review → byte-identical, only a `Claude:` label line added above it.
- `python3 -m unittest discover -s tests -q` → Ran 154, then 170 on re-run, all OK (> baseline 150: parallel units adding tests).
- Grep `grep -n "CLAUDE_\|AskUserQuestion\|phase-worker\|/poe:poe" skills/poe/{SKILL,GRILLING,INDEXING}.md` (lines cut at 140 chars):
```
skills/poe/SKILL.md:18:- Skill dir `<skill-dir>`: Claude: `${CLAUDE_SKILL_DIR}`. Codex: dir of this SKILL.md (path given in the skills list)
skills/poe/SKILL.md:19:- Session id: Claude: `${CLAUDE_SESSION_ID}`. Codex: `$CODEX_THREAD_ID` (unset → see Logs).
skills/poe/SKILL.md:20:- Question dialog: Claude: `AskUserQuestion`. Codex: `request_user_input` (Plan mode only). Unavailable or rejected →
skills/poe/SKILL.md:21:- `<cmd>` in `Next:` blocks, current harness only: Claude: `/poe:poe`. Codex: `$poe`.
skills/poe/SKILL.md:127:   - Claude: prefer the `poe:phase-worker` subagent bundled with this plugin (if it is not available under that name
skills/poe/SKILL.md:128:   - Codex: `spawn_agent` with `agent_type: "phase-worker"` (not listed → a built-in role) and `fork_turns: "none"` 
skills/poe/SKILL.md:226:dest="poe/<short-task-slug>/logs/${CLAUDE_SESSION_ID}"
skills/poe/SKILL.md:227:src=$(find "${CLAUDE_CONFIG_DIR:-$HOME/.claude}/projects" -name "${CLAUDE_SESSION_ID}.jsonl" | head -1)
skills/poe/INDEXING.md:54:- Claude: built-in read-only `Explore`, or `poe:phase-worker` told it is read-only.
skills/poe/INDEXING.md:55:- Codex: `spawn_agent` with `agent_type` `explorer` or `phase-worker` told it is read-only, `fork_turns: "none"`.
skills/poe/GRILLING.md:40:  - Claude: `AskUserQuestion`. Codex: `request_user_input`, one item in `questions[]` (add an `id`), ≤3 options, n
```
  - All hits on `Claude:`/`Codex:` lines; SKILL.md:226-227 are inside the block under the `Claude:` label (Logs). Codex-labelled hits (SKILL:128, INDEXING:55) name the Codex agent role `phase-worker`.

## Decisions and assumptions
- codex-facts over plan wording: spawn with `fork_turns: "none"` (v2) / `fork_context: false` (v1); session id `$CODEX_THREAD_ID`.
- Placeholders `<skill-dir>` and `<cmd>` defined once in Harness section, so path/command lines carry no Claude-only token. Claude sees `${CLAUDE_SKILL_DIR}`/`/poe:poe` in Harness lines (same values as before).
- Child id = last 36 chars of rollout filename (`tail -c 37`, POSIX). `${id:?}` stops the snippet when no rollout found.
- Fallback when CODEX_THREAD_ID unset: prose line (newest rollout with matching cwd, no parent_thread_id), keeps shell block short.
- GLOSSARY `Area` entry also says "own CLAUDE.md": left, brief allows Index entry only.

- Question dialog for Codex: `request_user_input` Plan mode only; GRILLING notes 1 item in `questions[]`, ≤3 options, no multiSelect/preview; else existing plain-text fallback.
- INDEXING Codex read-only worker: built-in `explorer` role or `phase-worker` told read-only.

## Next step / remaining work
- none. Manual Codex e2e (real subagent rollouts, casing of parent_thread_id) left to phase 3 validation.
