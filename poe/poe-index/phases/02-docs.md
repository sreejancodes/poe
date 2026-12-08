# Phase 02: INDEXING.md, SKILL.md, README

Depends on: nothing (codes against the CLI contract in `phases/01-script.md`). Runs **in parallel** with unit 01a (no shared files). Plan: `poe/poe-index/plan.md` (source of truth).

One unit: SKILL.md, INDEXING.md and README must agree, so one worker.

## Unit 02a: index mode docs

**Goal.** Plan Approach steps 2–4: write `skills/poe/INDEXING.md` (procedure + area templates), add `index` mode to SKILL.md, add README section.

**Inputs.** plan.md (all Decisions + Assumptions); `phases/01-script.md` "CLI contract" section only; `poe/docs/GLOSSARY.md`; `poe/docs/adr/0001-native-index-mode.md`; `skills/poe/SKILL.md`; `skills/poe/GRILLING.md` (model for INDEXING.md style/length); `README.md` (Usage, Analysis, Files sections).

**May change.** `skills/poe/INDEXING.md` (new), `skills/poe/SKILL.md`, `README.md`.

**INDEXING.md must cover** (terse, SKILL.md output style, aim ≤ ~150 lines):
- Script path: `${CLAUDE_SKILL_DIR}`-style absolute path as SKILL.md uses for other scripts (`/…/skills/poe/scripts/poe_index.py`; match how SKILL.md references `poe_results.py`).
- Off-limits paths: collect from CLAUDE.md / org / user instructions; pass each as `--exclude`; areas under them need user permission first.
- Greenfield (`scan` → `greenfield: true`): ≤3 AskUserQuestion questions (purpose, environment/run commands, planned layout) → root block via `write --commit <head>` (no commit if not git). Stop.
- Brownfield: `scan` → propose areas (AskUserQuestion, confirm/edit; show thresholds) → `changed --areas …` → nothing changed → reply "up to date", no workers → else one fresh read-only worker per changed area, deepest first, parallel when independent (siblings), parents after children so they cite children's one-liners. Root last with `--commit <head>`.
- Worker brief template: area path, its `scan` files slice, its `trace` slice (analysis areas), area template, current CLAUDE.md full text + `block` flag, children's one-liners; read only key files, skip notebook outputs, data by header/columns only, never off-limits paths; don't duplicate user text outside block; edited block → keep edits that still hold, update rest. Returns: block text, hand edits kept / changed, contradictions (user text vs code, quote + evidence). Worker writes nothing; orchestrator writes via `write`. Worker type: built-in read-only (`Explore`) or `poe:phase-worker` told read-only.
- Contradictions: one AskUserQuestion per contradiction (keep yours / take index); apply; if user text is outside block and user picks "take index", index states the code fact and reply notes the outside text is stale (never edit outside text).
- Unchanged areas not rebuilt (edits stay). `orphan_blocks` → listed in reply, not touched.
- Templates: root block (≤ ~60 lines: what it is, run/test, conventions, one-line map per area); area block (≤ ~80 lines: purpose; key files 1 line each; entry points; where to change common things; tests; gotchas; sub-areas 1 line each). Analysis area adds: notebook → question → inputs → outputs table; output → writer table from `trace` (`untraced` shown as such); link `poe/docs/ANALYSIS_LOG.md` / records when present. No paper figure map.
- Reply: areas written/unchanged, hand edits kept vs changed, contradictions resolved, orphans; ≤ ~8 bullets. Logs copied only if an active task is unambiguous (as Note mode).

**SKILL.md edits** (minimal, existing style):
- Operating modes: `index`: build/refresh the index (see `INDEXING.md`, read it before starting). May write only `poe:index` marker blocks in CLAUDE.md files. Reply line.
- Logs section mode list: add `index`.
- Do not touch the built-in `/init` or other modes.

**README edits.** Usage line `/poe:poe index`; short `## Index` section (what it writes, markers, incremental via commit, hand edits merged, nested CLAUDE.md lazy-load caveat, still plain readable files); Files section notes CLAUDE.md blocks live outside `poe/`; Repository layout lists `INDEXING.md`, `poe_index.py`.

**Non-goals.** Script code; tests; new modes beyond `index`; changing other modes' wording; GLOSSARY/ADR edits (report needed changes in notes instead).

**Verify.**
```sh
grep -n "index" skills/poe/SKILL.md README.md
grep -n -e "poe_index.py" -e "--exclude" -e "--commit" -e "orphan" -e "untraced" -e "AskUserQuestion" skills/poe/INDEXING.md
wc -l skills/poe/INDEXING.md
claude plugin validate . 2>&1 || echo "validate not available"
```
Also check by reading: every subcommand/flag/field INDEXING.md names exists in the CLI contract (list them in notes).

**Done when.** All three files updated; every plan Decision about procedure reflected in INDEXING.md (checklist in notes, one line per Decision); verify output in notes.

**Progress notes.** `poe/poe-index/progress/02a-docs.md`
