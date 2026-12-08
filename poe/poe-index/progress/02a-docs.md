# Unit 02a: done
## Done so far
- Read brief, plan, CLI contract (01-script.md section only), GLOSSARY, ADR 0001, SKILL.md, GRILLING.md, README. Did not read poe_index.py/tests.
- SKILL.md references scripts as `python3 "${CLAUDE_SKILL_DIR}/scripts/poe_results.py" .` → INDEXING.md uses `python3 "${CLAUDE_SKILL_DIR}/scripts/poe_index.py" ...`.
- Wrote skills/poe/INDEXING.md (139 lines).
- SKILL.md: argument-hint gets `index`; Operating modes gets `index` line (read INDEXING.md first, allowed writes = poe:index marker blocks via `write`, no task dir, logs as Note mode, reply ≤ ~8 bullets); Logs list gets `index`. Tried a separate `## Index mode` section; folded into the mode line instead (more minimal). No other mode touched.
- README: Usage line `/poe:poe index`; Usage bullet **Index**; new `## Index` section (before Files); Files section note (blocks live in CLAUDE.md outside `poe/`); Repository layout lists INDEXING.md + poe_index.py.
## Files changed or produced
- skills/poe/INDEXING.md (new), skills/poe/SKILL.md (+4/-2), README.md (+23)
## Tests run and observed results
- `grep -n "index" skills/poe/SKILL.md README.md` → SKILL.md:4 (argument-hint), :38 (mode line), :209 (Logs list); README.md:67 usage, :80 bullet, :106-111 Index section, :162 Files note, :192/:195 layout.
- `grep -n -e poe_index.py -e --exclude -e --commit -e orphan -e untraced -e AskUserQuestion skills/poe/INDEXING.md` → hits at 10-13 (script lines), 17 (--exclude off-limits), 21/31/79 (AskUserQuestion), 22/42 (--commit), 58/123/128 (untraced), 137 (orphan_blocks).
- `wc -l skills/poe/INDEXING.md` → 139.
- `claude plugin validate .` → "Validation passed with warnings" (pre-existing: no version in plugin.json/marketplace, no icon). Provides skills poe:poe, agents poe:phase-worker.
## Decision checklist (plan Decision → INDEXING.md)
- Native mode, orchestrator + read-only workers, no repowise → Rules + Worker brief (Explore / phase-worker read-only, workers write nothing).
- Root + per-area CLAUDE.md → intro, Root/Area templates, Brownfield 5–7.
- Marker blocks only, append if absent, outside untouched → Rules bullet 1 + `write` usage line 15; Contradictions "Never edit outside text".
- Freshness via recorded commit, incremental, no auto-refresh → Greenfield 2, Brownfield 3 (`changed`), 7 (`--commit <head>`), "Not git ... full: true".
- Areas proposed, user confirms/edits once, thresholds shown, recursive → Brownfield 2 (re-asked only when list changes).
- Analysis areas: notebook→question→inputs→outputs, output→writer, untraced, data by header only, ANALYSIS_LOG links, no paper map → Brownfield 4 (`trace`), Worker brief (trace slice, notebook sources only, data header only), Analysis template + notes.
- Greenfield ≤3 questions, root only → Greenfield 1–3.
- Mechanics in poe_index.py, workers prose only → Rules bullet 2.
- Hand-edit merge (hash, edited flag, keep edits that hold, don't duplicate outside text, contradictions asked once each, reply lists kept vs changed, unchanged areas not rebuilt) → Worker brief (Block flag, rules, HAND EDITS/CONTRADICTIONS return), Contradictions section, Brownfield 5 "Unchanged area → not rebuilt", Reply.
- Assumptions: off-limits org rule → Rules bullet (`--exclude`, permission); `/init` untouched → SKILL.md + README; logs as Note mode → Reply + SKILL.md; block sizes ≤60/≤80 → template headings.
## Subcommands/flags/fields named in INDEXING.md (all confirmed in CLI contract)
- subcommands: scan, trace, changed, write ✓
- flags: --max-files 20, --max-lines 3000, --exclude (repeatable), --areas A [A ...], --commit <sha> ✓
- scan fields: greenfield, head, areas (path, files, lines, parent), files (path, bytes, lines) ✓
- trace fields: outputs (output, writer, call), writer `untraced`, unresolved_calls, writer forms nb.ipynb#heading / script.py:line ✓
- changed fields: changed, block none|clean|edited, claude_md, full, orphan_blocks ✓
- write: adds markers + hash, commit line from --commit ✓; errors exit 1 + {"error"} on stderr, files untouched ✓
## Decisions and assumptions
- Worker gets CLAUDE.md path + block flag and reads full text itself (not pasted into brief) to keep orchestrator lean.
- Long scan slice → temp JSON file path instead of inline.
- Previous areas recovered from root block's map lines marked "(has own CLAUDE.md)"; area question skipped when proposal == previous list ("confirm once").
- Root always rewritten (new `--commit`) when anything was written; root unchanged → orchestrator reuses current block text, updates map lines, no worker. Same for unchanged parent whose child one-liner changed.
- Worker keeps user's in-block text in draft on contradiction; "take index" swaps in index text.
- Contradiction options neutral (`Keep yours` / `Take index`), no Recommended.
## Contract/plan gaps (for orchestrator)
- `changed`: root changed when orphan_blocks non-empty → root rebuilt every run while an orphan exists; "up to date" unreachable then. Suggest dropping that rule (orphans reported anyway).
- No contract field listing existing area blocks; INDEXING.md infers previous areas from root map prose (orphan_blocks catches dropped ones).
- Re-writing an unchanged-but-hand-edited block (root commit bump, parent sub-area line swap) re-hashes it → becomes `clean`; next rebuild treats edits as generated, merge not triggered. Possible fix: a write option keeping edited status, or accept.
- GLOSSARY/ADR: no change required. Optional: term "orphan block" if used in docs (README calls it "stale block").
## Next step / remaining work
- none; orchestrator review.
