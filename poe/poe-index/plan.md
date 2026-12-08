# poe index

## Decisions

- Build `index` as a native poe mode: orchestrator lists the tree cheaply, fans out read-only workers per area, writes the index files. No repowise, no new deps. Why: repowise is code-only (no notebooks/data/figures), heavy deps, AGPL; plan/split/execute too heavy for an init command. See [ADR 0001](../docs/adr/0001-native-index-mode.md).
- Output: short root `CLAUDE.md` (what it is, run/test, conventions, one-line map per area) + one `CLAUDE.md` per major area dir. Why: Claude Code loads nested CLAUDE.md only when the agent works in that subtree, so detail costs context only when needed.
- Existing CLAUDE.md: index writes only between `<!-- poe:index start -->` / `<!-- poe:index end -->` markers (appended if absent); user text outside untouched; re-run rebuilds just the block (see hand-edit merge below). Why: safe on brownfield, idempotent.
- Freshness: block records the git commit it was built at; re-running `index` re-indexes only areas changed since then. No auto-refresh from execute/analyse. Why: simple, user-controlled.
- Areas: orchestrator proposes, user confirms or edits once. A dir is an area when too big to read whole (default ~20 files or ~3k lines), checked recursively, no depth cap; smaller dirs described in parent's CLAUDE.md. Why: depth follows repo size; user controls where files are written.
- Analysis areas map notebook -> question -> inputs -> outputs, and every output (figure/table/intermediate) -> notebook#heading that writes it (found by searching save calls; unfound = `untraced`). Data files by name/size/columns only, never bulk-read. Links ANALYSIS_LOG/records when present. No paper figure map: poe doesn't know or write the paper; user may add paper labels outside the poe block. Why: paper-agnostic, works for one section or whole paper, cheap to refresh.
- Greenfield (empty/near-empty repo): ask ≤3 questions (purpose, environment/run commands, planned layout), write root CLAUDE.md block only. Areas appear on later re-runs. Why: useful from day one, no stale stubs.
- Mechanics in new stdlib script `poe_index.py` (tree + sizes, proposed areas, output->writer trace, areas changed since commit, marker-block replace), with tests; workers write only prose. Why: matches repo pattern, reliable, testable.
- Hand edits inside a block are merged, not skipped or overwritten. Each block stores a hash of its content; mismatch = hand-edited. When rebuilding an edited block, the worker gets the edited block, keeps edits that still match the code, and updates the rest. Workers always read user text outside the block and don't duplicate it. Contradictions between user text (inside or outside the block) and the code are returned; orchestrator asks the user once per contradiction (keep yours / take index). Reply lists hand edits kept vs changed. Areas whose code hasn't changed aren't rebuilt, so their edits stay as they are. Why: skipping leaves the index stale and overwriting loses edits; this keeps both and only asks about real conflicts.

## Objective

New `index` mode: build an **index** (root + nested CLAUDE.md files, see `poe/docs/GLOSSARY.md`) so an agent knows what the project is and where to look/change things without reading it all. Works on code and analysis folders, greenfield and brownfield.

## Scope

- In: `index` mode in SKILL.md; `skills/poe/INDEXING.md` (mode procedure + per-area content template, like GRILLING.md); `skills/poe/scripts/poe_index.py`; `tests/test_poe_index.py` + fixtures; README section.
- Out: repowise/MCP/graph DB; auto-refresh from other modes or git hooks; paper figure map; embeddings/search; reading data file contents beyond header/columns.

## Assumptions

- Invocation: `/poe:poe index` (full or incremental, chosen automatically from whether a block with a commit exists). Writes only CLAUDE.md files inside marker blocks; no `poe/<slug>/` task dir (logs copied only if an active task is unambiguous, as Note mode).
- Not a git repo → full build every run, no commit recorded.
- Ignored: `.git`, gitignored files, `poe/`, `node_modules`, venvs, build/dist, caches. Files listed from `git ls-files` + untracked-not-ignored when in git; else walk with the same skip list.
- Large/binary files (data, images) counted by size, not lines.
- Output->writer trace: regex over `.ipynb` code cells and `.py`/`.R` scripts for save calls (`savefig`, `to_csv`, `to_parquet`, `write_h5ad`, `np.save`, `ggsave`, `write.csv`, `saveRDS`, ...) with a string-literal path; heading = nearest preceding markdown `#` heading in the notebook. Non-literal paths → `untraced`.
- Root block ≤ ~60 lines; area block ≤ ~80 lines. Area template: purpose; key files (1 line each); entry points; where to change common things; tests; gotchas; sub-areas (1 line each). Analysis areas add notebook and output->writer tables.
- Commit recorded as `<!-- poe:index commit=<sha> -->` inside the root block.
- Block hash = sha256 of the text between markers excluding the commit line, stored in the start marker: `<!-- poe:index start hash=<12 hex> -->`. Missing hash (old/hand-made block) → treated as edited. Commit-only rewrite keeps the stored hash, so a hand-edited root stays flagged edited.
- Orphan blocks (poe block in a dir no longer an area) are reported only; they don't mark root changed.
- Org rule respected: workers never read files the user has marked off-limits; areas under such paths need user permission.
- Existing built-in `/init` untouched.

## Approach

1. `poe_index.py` subcommands (stdlib, Python 3.9+, JSON to stdout):
   - `scan <root>`: files, sizes, line counts; proposed areas (size rule, recursive); greenfield flag.
   - `trace <root>`: output -> writer list (file, notebook#heading or script:line, or `untraced`).
   - `changed <root>`: areas with files changed since the commit in the root block (none recorded → all); also flags each area's CLAUDE.md block as hand-edited when its hash doesn't match.
   - `write <file> <content-file>`: replace or append the marker block, storing the new hash; never touches text outside it. Broken markers (start without end, duplicates) → error, file left unchanged.
2. INDEXING.md procedure:
   - Greenfield → ≤3 questions (AskUserQuestion) → root block via `write`.
   - Else `scan` → propose areas via AskUserQuestion (confirm/edit) → `changed` picks areas to (re)build → one fresh read-only worker per area (parallel where independent, deepest first so parents can cite children's one-liners) given the area path, its `scan`/`trace` slice, the template, the current CLAUDE.md (user text + block, with the hand-edited flag) → returns block text + hand edits kept/changed + contradictions → orchestrator asks the user once per contradiction (AskUserQuestion: keep yours / take index), applies answers, writes with `write` → root block last, with commit.
3. SKILL.md: add `index` to Operating modes (allowed writes: CLAUDE.md marker blocks only) + pointer to INDEXING.md; Logs list gets `index`.
4. README: Usage line + short Index section; Files section notes CLAUDE.md blocks.

## Acceptance criteria

- `/poe:poe index` on a brownfield repo writes root + per-area CLAUDE.md blocks; user text outside blocks byte-identical before/after.
- Re-run with no changes → no worker dispatched; after editing one area → only that area (and root map line if needed) rebuilt.
- Analysis fixture: every saved figure in fixture notebooks listed with correct notebook#heading; a non-literal save path listed as `untraced`.
- Hand-edited block in a changed area: rebuilt with the edits that still hold kept; a contradicting edit triggers one question; the reply lists edits kept vs changed. Hand-edited block in an unchanged area: not touched.
- Index content doesn't repeat user text that sits outside the block.
- Greenfield fixture: `scan` flags greenfield; mode asks ≤3 questions, writes root only.
- No new dependencies; `poe_index.py` runs on Python 3.9 stdlib.
- Reply terse, per SKILL.md output style.

## Risks

- Generated prose drifts from code between runs → commit recorded; re-run is cheap. Stale until re-run (accepted).
- Nested CLAUDE.md written into dirs user doesn't want touched → user confirms areas first.
- Size thresholds wrong for some repos → shown in proposal; user edits list.
- Regex trace misses dynamic paths → shown as `untraced`, not guessed.
- Workers reading big data/notebooks blow context → workers get `scan` slice and read only key files; notebook outputs skipped; data by header only.
- Worker merge silently drops a hand edit → reply lists edits kept vs changed so the user can check; git diff shows it too.
- Runs with edited blocks ask more questions → only for real contradictions.
- Nested CLAUDE.md lazy-load behaviour depends on Claude Code → documented in README; still readable as plain files.

## Validation

- `python3 -m unittest discover tests` (existing + new `test_poe_index.py`): scan area proposal, greenfield flag, trace incl. `untraced`, changed-since-commit on a temp git repo, `write` preserves outside text, stores hash, is idempotent, refuses broken markers; `changed` flags hash mismatch and missing hash as hand-edited.
- Fixtures: `tests/fixtures/index/` with a small code tree, an analysis tree (notebook + figures + data), an existing user CLAUDE.md, an empty repo.
- Manual dry run: `/poe:poe index` on this repo and on one analysis folder; check block sizes, map accuracy, outside text untouched, re-run incremental.
