# Phase 01: `poe_index.py` + tests

Depends on: nothing. Plan: `poe/poe-index/plan.md` (source of truth; read first).

Two units, **sequential** (same script + test file): 01a then 01b. Phase 02 runs in parallel, coding against the CLI contract below, so **do not change the contract**; a needed change → stop, note it in progress, return `blocked`.

## CLI contract (shared with phase 02)

`python3 skills/poe/scripts/poe_index.py <subcommand> ...`. JSON to stdout (`indent=2`, sorted lists, rel paths with `/`). Errors: exit 1, `{"error": "..."}` to stderr, files untouched.

**Ignore rules (all subcommands).** In git: `git ls-files` + `git ls-files --others --exclude-standard`. Not git: walk. Both then drop: `.git/`, `poe/`, `node_modules/`, `.venv/`, `venv/`, `env/`, `build/`, `dist/`, `__pycache__/`, `.ipynb_checkpoints/`, `.pytest_cache/`, `.mypy_cache/`, `.tox/`, `*.egg-info/`, and every `--exclude <rel-path>` (repeatable; a file or dir; user's off-limits paths; never opened or stat'ed beyond listing).

**`scan <root> [--max-files 20] [--max-lines 3000] [--exclude P]...`**
```json
{"root": "<abs>", "git": true, "head": "<sha>|null", "greenfield": false,
 "files": [{"path": "src/a.py", "bytes": 120, "lines": 10}],
 "areas": [{"path": "src", "parent": "", "files": 31, "lines": 4200}]}
```
- `lines`: null for binary (NUL in first 8 KB), >1 MB, or data/image ext (`.csv .tsv .parquet .h5ad .h5 .rds .npy .npz .pkl .xlsx .png .jpg .jpeg .svg .pdf .gif .tif .tiff`). Null counts 0 toward area lines.
- Area: a dir (not root) whose recursive totals exceed `max-files` files or `max-lines` lines; checked recursively under every dir, no depth cap. `parent` = nearest ancestor area, `""` = root.
- `greenfield`: true when ≤3 files remain after dropping `README*`, `LICENSE*`, `CHANGELOG*`, `CLAUDE.md`, `.gitignore`, `.gitattributes`.

**`trace <root> [--exclude P]...`**
```json
{"outputs": [{"output": "figures/umap.svg", "writer": "nb/clust.ipynb#UMAP", "call": "savefig", "exists": true},
             {"output": "figures/x.svg", "writer": "untraced", "call": null, "exists": true}],
 "unresolved_calls": [{"writer": "nb/clust.ipynb#Loop", "call": "savefig", "reason": "non-literal path"}]}
```
- Scans `.ipynb` code cells, `.py`, `.R`. Save calls: `savefig`, `to_csv`, `to_parquet`, `to_excel`, `to_pickle`, `write_h5ad`, `np.save`/`np.savez`, `ggsave`, `write.csv`, `write_csv`, `saveRDS`, `pickle.dump` (open(...) literal). First string-literal arg (plain or raw; f-strings = non-literal).
- Writer: notebook → `path.ipynb#<nearest preceding markdown heading text>` (any `#` level; none → `path.ipynb`); script → `path.py:<line>`.
- Literal path resolved relative to writer's dir; not found → relative to root; `output` = root-relative normalised path; `exists` per resolution.
- Every file on disk with a data/image ext above not matched by any literal → `writer: "untraced"` (may include raw inputs; the area worker tells inputs from outputs). Files never opened.

**`changed <root> --areas A [A ...] [--exclude P]...`** (areas = user-confirmed list, may differ from `scan`)
```json
{"recorded": "<sha>|null", "head": "<sha>|null", "full": false,
 "root": {"claude_md": "CLAUDE.md", "changed": true, "block": "none|clean|edited"},
 "areas": [{"path": "src", "claude_md": "src/CLAUDE.md", "changed": false, "block": "clean"}],
 "orphan_blocks": ["old/CLAUDE.md"]}
```
- `recorded`: from `<!-- poe:index commit=<sha> -->` in root CLAUDE.md block. Changed files = `git diff --name-only <recorded> HEAD` + `git status --porcelain` (incl. untracked-not-ignored), after ignore rules.
- Root and area CLAUDE.md files are not counted as changed files (block state comes from the hash). Changed files via `git diff --relative` + untracked list, so a subfolder root works (01b).
- Each changed file → deepest area containing it; none → root. Area with no block → changed. `full` (all changed) when: not git, no recorded commit, or recorded commit unknown to git.
- Root also changed when any area is changed only because it has no block (map line needed). `orphan_blocks` do **not** mark root changed (amended after 02a, user decision).
- `block`: `none` (no markers), `clean` (hash matches), `edited` (mismatch or no hash attr). Broken markers → error.
- `orphan_blocks`: CLAUDE.md files with a poe block in dirs not in `--areas` and not root. Reported only, never touched.

**`write <file> <content-file> [--commit <sha>]`**
```json
{"file": "src/CLAUDE.md", "action": "created|appended|replaced|unchanged", "hash": "<12 hex>"}
```
- Block: `<!-- poe:index start hash=<12hex> -->\n<content>\n<!-- poe:index end -->`. `--commit` → first content line `<!-- poe:index commit=<sha> -->`.
- Content normalised to end with exactly one `\n`. Hash = first 12 hex of sha256 of UTF-8 text between the start-marker line's `\n` and the end-marker line (i.e. the normalised content), **excluding the commit line** (amended after 02a, user decision).
- `--commit` given and existing block's content equals new content ignoring commit lines → only the commit line is replaced; the existing `hash=` attr is kept as-is (absent stays absent), so `edited` stays `edited`, `clean` stays `clean`. Action `replaced` (`unchanged` if commit also same).
- No file → create (parent dir must exist, else error). No block → append, separated from existing text by one blank line. Block present → replace it only. Bytes outside the block unchanged. Same content → `unchanged`, file not rewritten.
- Broken markers (start w/o end, end w/o start, >1 start, end before start) → error, file unchanged. Start marker matched with or without `hash=`.

General: Python 3.9 stdlib only (no `X | Y` types, no `match`); style of `poe_results.py` (module docstring with usage, small functions, `main(argv) -> int`). Git via `subprocess.run([...], cwd=root)`, missing `git` = not git.

## Unit 01a: skeleton, `scan`, `write`

**Goal.** Create `poe_index.py` with CLI + shared ignore/listing code, `scan` and `write`; their tests and fixtures. `trace`/`changed` subcommands registered but may print `{"error": "not implemented"}` exit 1.

**Inputs.** plan.md; this brief; `poe/docs/GLOSSARY.md`; `poe/docs/adr/0001-native-index-mode.md`; `skills/poe/scripts/poe_results.py` (docstring, argparse, `main` only, skim); `tests/test_poe_results.py` lines 1–40 (test style).

**May change.** `skills/poe/scripts/poe_index.py` (new), `tests/test_poe_index.py` (new), `tests/fixtures/index/` (new: `code/` small code tree with one nested dir, `existing/CLAUDE.md` with user text before and after a block, `existing/CLAUDE.broken.md` start w/o end, `greenfield/README.md` only).

**Non-goals.** `trace`, `changed`; INDEXING.md/SKILL.md/README; thresholds as config files; any other script.

**Tests (min).** scan: area proposal with low `--max-files`/`--max-lines` incl. nested area + `parent`; `lines` null for binary/data ext; ignore list + `--exclude`; non-git walk and git (temp `git init` copy, skip if no git); greenfield true for `greenfield/`, false for `code/`. write: create; append keeps prior bytes; replace keeps outside text byte-identical; hash stored + matches recompute; second identical write → `unchanged` + same bytes; `--commit` line; broken markers → exit 1, file bytes unchanged. Tests copy fixtures to a temp dir before writing.

**Verify.**
```sh
python3 -m unittest tests.test_poe_index -v
python3 -m unittest discover tests
python3 skills/poe/scripts/poe_index.py scan . | head -40
grep -nE '\| None|match .*:$' skills/poe/scripts/poe_index.py || echo "no 3.10+ syntax"
```

**Done when.** All tests pass (output in notes); outside-text byte-identity tested; contract fields exactly as above.

**Progress notes.** `poe/poe-index/progress/01a-scan-write.md`

## Unit 01b: `trace`, `changed`

Depends on 01a verified.

**Goal.** Implement `trace` and `changed` per contract, reusing 01a's listing, ignore and marker-parsing code; tests + analysis fixture.

**Inputs.** plan.md; this brief; `progress/01a-scan-write.md`; `skills/poe/scripts/poe_index.py`; `tests/test_poe_index.py`; GLOSSARY + ADR 0001.

**May change.** `skills/poe/scripts/poe_index.py`, `tests/test_poe_index.py`, `tests/fixtures/index/analysis/` (new: `notebooks/clust.ipynb` with ≥2 markdown headings, literal `savefig("../figures/umap.svg")`, literal `to_csv`, one f-string `savefig(f"figures/{n}.svg")`; `figures/umap.svg`, `figures/loop_1.svg` (untraced), `data/counts.csv` small; `scripts/prep.py` with literal `to_parquet`). Keep notebook minimal valid nbformat 4 JSON, no outputs.

**Non-goals.** Reading data contents; guessing non-literal paths; deleting orphan blocks; changing `scan`/`write` behaviour beyond refactors that keep 01a tests green.

**Tests (min).** trace: every literal save listed with correct `nb#heading` / `script:line`; f-string → `unresolved_calls`; `loop_1.svg` → `writer: "untraced"`; `exists` correct. changed (temp git repo, skip if no git): no recorded commit → `full`; after `write --commit HEAD` on root + area blocks and no edits → nothing changed; edit one file in one area → only that area changed, root not; edit root-level file → root changed only; untracked new file counted; area without block → changed + root changed; hand-edit inside a block → `edited`; block without `hash=` → `edited`; orphan block reported and root not changed by it; unknown recorded sha → `full`; non-git dir → `full`.

**Verify.**
```sh
python3 -m unittest tests.test_poe_index -v
python3 -m unittest discover tests
python3 skills/poe/scripts/poe_index.py trace tests/fixtures/index/analysis
python3 skills/poe/scripts/poe_index.py changed . --areas skills tests
```

**Done when.** All tests pass (output in notes); trace output on fixture matches plan acceptance (every figure with correct heading; non-literal → untraced).

**Progress notes.** `poe/poe-index/progress/01b-trace-changed.md`

## Unit 01c: review fixes (added during execute)

Depends on 01b. From fresh-context review of 01a/01b. Runs while 03a's read-only workers run; 03a writes wait for it.

**Goal.** Fix, each with a regression test:
1. `write --commit <rev>`: resolve to full sha via `git rev-parse --verify <rev>^{commit}` (cwd = file's dir); not resolvable → exit 1, file unchanged. Stored commit always a hex sha.
2. `--exclude` absolute path → made relative to root (if under root; else ignored, since it can't be listed). Never lose the leading `/` silently.
3. Root inside a git work tree but itself gitignored (`git check-ignore -q .` true) → treat as not git (walk).
4. Unreadable/unstat-able file (dangling symlink, EACCES) → walk mode skips non-regular files; stat/read errors → `lines: null` (scan) / skip file (trace); never crash the subcommand.
5. `literal_path`: path = the call's first positional argument only (or path keyword); first positional non-literal → unresolved, don't fall through to later literals. Exception kept for R calls where path is 2nd positional (`write.csv`, `write_csv`, `saveRDS`, `ggsave` 1st positional is filename → check R semantics: `write.csv(x, file)`, `write_csv(x, file)`, `saveRDS(object, file)`, `ggsave(filename, plot)`, `pickle.dump(obj, open(path))`).
6. Comment detection: `#` counts only outside string literals.
7. `call_arguments`: ignore quotes inside `#` comments in multi-line calls.
8. `write` returns the hash actually stored in the start marker (`null` when absent).

**May change.** `skills/poe/scripts/poe_index.py`, `tests/test_poe_index.py`. Contract otherwise unchanged.

**Verify.** `python3 -m unittest tests.test_poe_index -v`; `python3 -m unittest discover tests`; `/usr/bin/python3 -m unittest tests.test_poe_index` (3.9); `python3 skills/poe/scripts/poe_index.py trace tests/fixtures/index/analysis` unchanged from 01b output.

**Progress notes.** `poe/poe-index/progress/01c-review-fixes.md`
