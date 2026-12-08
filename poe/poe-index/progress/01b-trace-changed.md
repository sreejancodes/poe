# 01b: trace, changed (+ write amendment)

## Status
done

## Done so far
- Read brief (incl. amendments), plan, 01a notes, 02a notes, GLOSSARY, ADR, poe_index.py, tests.
- write amendment: `without_commit_lines`; `block_hash` excludes commit lines; `build_inner`/`build_block` split; `find_block` also returns `inner_start`; `write_block` with `--commit` and existing content equal ignoring commit lines -> replaces only the inner text (commit line), start marker line kept byte-identical (hash attr or its absence).
- trace + changed implemented, CLI wired, module docstring extended.
- Fixture `tests/fixtures/index/analysis/`: notebooks/clust.ipynb (nbformat 4, no outputs; headings Clustering/UMAP/Markers/Loop; `savefig("../figures/umap.svg")`, `to_csv("tables/markers.csv")`, commented `# plt.savefig("figures/old.svg")`, `savefig(f"figures/{n}.svg")`), figures/umap.svg, figures/loop_1.svg, data/counts.csv, scripts/prep.py (`to_parquet("data/counts.parquet")` line 4).
- Tests: replaced `test_trace_and_changed_not_implemented_yet`; 01a `test_commit_line_is_first_content_line_and_hashed` -> `..._and_not_hashed` (hash = sha12("Body.\n")). New classes: WriteCommitOnlyTest (5), TraceTest (3), TraceCallsTest (2), ChangedTest (12, skip w/o git), ChangedNoGitTest (1).
- Renamed loop var `match` -> `found` in find_save_calls so the brief's 3.10-syntax grep stays clean.

## Files changed
- skills/poe/scripts/poe_index.py
- tests/test_poe_index.py
- tests/fixtures/index/analysis/** (new)

## Decisions
- trace call regex: `\b(np.savez|np.save|pickle.dump|write.csv|savefig|to_csv|to_parquet|to_excel|to_pickle|write_h5ad|ggsave|write_csv|saveRDS)\s*\(`; args split by balanced-paren scanner (≤2000 chars, handles multi-line calls, quotes).
- Path = first argument that is exactly one string literal; keyword args considered only if name in {file, filename, fname, path, path_or_buf, filepath}; f/F prefix -> non-literal; no literal arg -> unresolved "non-literal path" (e.g. `to_csv(out_path, sep=",")`). pickle.dump: arg `open(<literal>, ...)`.
- Call skipped when `#` appears earlier on its line (commented out; R + Python).
- Notebook heading: last markdown heading line (`#`..`######`) in any preceding markdown cell; trailing `#`s stripped. Unreadable notebook/script -> skipped silently.
- Output resolution: writer dir first (exists -> use), else root-relative; absolute literals made root-relative via relpath; excluded paths never stat'ed (exists false).
- Untraced = listed files (after ignore rules) with DATA_EXTENSIONS not equal to any traced output. outputs sorted by (output, writer, call); unresolved by (writer, call).
- changed files = `git diff --name-only --no-renames --relative -z <recorded> HEAD` ∪ `git diff ... HEAD` (staged+unstaged) ∪ `git ls-files --others --exclude-standard` (all relative to root, works in subdir of a repo); then ignore rules/--exclude. Equivalent to contract's diff + `status --porcelain` (porcelain prints repo-root paths, so not used directly).
- **Index CLAUDE.md files (root + given areas) are skipped in changed-file detection** (their state is the hash). Without this, writing/committing the index itself marks every area changed and "re-run with no changes -> no worker" is unreachable.
- full also when HEAD missing (no commits). Root changed = full, or a changed file maps to root, or an area has no block. Hand-edited block alone does not mark changed.
- Areas normalised like --exclude, deduped, sorted; root (`""`/`.`) as area -> error.
- Orphans: listed CLAUDE.md files outside root/areas with markers; broken markers there count as orphan (no error). Broken markers in root/area CLAUDE.md -> error exit 1.

## Tests
- `python3 -m unittest tests.test_poe_index -v` -> Ran 43 tests, OK (git present, ChangedTest ran).
- `python3 -m unittest discover tests` -> Ran 131 tests, OK.
- `python3 skills/poe/scripts/poe_index.py trace tests/fixtures/index/analysis` ->
  - data/counts.csv untraced, call null, exists true
  - data/counts.parquet scripts/prep.py:4 to_parquet exists false
  - figures/loop_1.svg untraced exists true
  - figures/umap.svg notebooks/clust.ipynb#UMAP savefig exists true
  - tables/markers.csv notebooks/clust.ipynb#Markers to_csv exists false
  - unresolved: notebooks/clust.ipynb#Loop savefig "non-literal path"
- `python3 skills/poe/scripts/poe_index.py changed . --areas skills tests` -> recorded null, head 1c34dee..., full true, root changed/none, skills+tests changed/none, orphan_blocks ["tests/fixtures/index/existing/CLAUDE.md"].
- `grep -nE '\| None|match .*:$' ...` -> "no 3.10+ syntax". ast.parse feature_version (3,9) OK on script + tests.

## Contract concerns
- Index CLAUDE.md files excluded from changed detection (interpretation, not in contract text; needed for idempotent re-run). INDEXING.md may want to mention it.
- Test fixture `tests/fixtures/index/existing/CLAUDE.md` shows up as an orphan block when indexing this repo (expected; orchestrator can --exclude tests/fixtures or ignore).

## Next
- none; orchestrator review.
