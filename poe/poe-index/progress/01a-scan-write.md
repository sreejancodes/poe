# 01a: skeleton, scan, write

## Status
done

## Done so far
- Read brief, plan, glossary, ADR, poe_results.py style.
- Fixtures under `tests/fixtures/index/`: `code/` (README.md, main.py, src/{__init__,core,util}.py, src/io/{__init__,read,write}.py, data/counts.csv, tests/test_core.py); `existing/CLAUDE.md` (user text before+after block, hash=000000000000); `existing/CLAUDE.broken.md` (start w/o end); `greenfield/README.md`.
- `skills/poe/scripts/poe_index.py`: CLI (scan/trace/changed/write registered), listing + ignore helpers, scan, marker-block parsing, write. trace/changed -> `{"error": "not implemented"}` exit 1 (01b).
- `tests/test_poe_index.py`: 21 tests (ScanAreasTest, ScanFilesTest, WriteTest).
- Fix after first pass: git mode now applies ignore/--exclude before `is_file()` so excluded paths are never stat'ed.

## Files changed
- skills/poe/scripts/poe_index.py (new)
- tests/test_poe_index.py (new)
- tests/fixtures/index/** (new)

## Decisions
- `poe/` ignored only as top-level dir (repo has `skills/poe/`); other ignore dirs match at any depth (gitignore style); `*.egg-info` any dir component.
- Area = dir whose recursive totals strictly exceed max-files or max-lines.
- Greenfield drop patterns matched on basename at any depth; ≤3 remaining -> true.
- Line count = number of `\n` (+1 if last byte not `\n`); empty file 0.
- Ext check case-insensitive (`plot.SVG` -> null lines).
- `--exclude` normalised: posix normpath, strip leading `./` and slashes.
- git detection: `git rev-parse --is-inside-work-tree`; head via `rev-parse --verify --quiet HEAD` (null before first commit). Scan of a subdir of a git repo -> git true, head = enclosing repo HEAD, paths relative to the subdir.
- Git listing uses `-c core.quotepath=off ls-files -z` (+ `--others --exclude-standard`); tracked-but-deleted files dropped.
- write: `unchanged` only when rebuilt file text is identical (same inner + same stored hash); same inner but stale/missing hash -> `replaced`.
- write: content containing marker lines -> error.
- write: append separator: none if file empty or ends `\n\n`, `\n` if ends `\n`, `\n\n` otherwise. Block always followed by `\n` on create/append; on replace the original line break after end marker is kept.
- Files read/written with `newline=""` so CRLF outside block is preserved.
- `write` output `file` = path as given (posix).
- Errors: exit 1, `{"error": ...}` JSON on stderr. argparse usage errors still exit 2 (argparse default), not changed.
- Shared helpers for 01b: `run_git(root, args)`, `is_git_work_tree`, `git_head`, `normalise_exclude`, `is_ignored(rel, excludes)`, `list_files(root, excludes) -> (git, paths)`, `DATA_EXTENSIONS`, `find_block(text)` -> None | {start, end, hash, inner} (raises `PoeIndexError` on broken markers), `block_hash(inner)`, `read_text`, `PoeIndexError`.

## Tests
- `python3 -m unittest tests.test_poe_index -v` -> Ran 21 tests, OK (git test ran; git present).
- `python3 -m unittest discover tests` -> Ran 109 tests, OK.
- `python3 skills/poe/scripts/poe_index.py scan . | head -40` -> root abs path, git true, head 1c34dee..., greenfield false, files list (.claude-plugin/marketplace.json 310 B 12 lines, ...). Areas on repo (defaults): tests (parent "", 32 files), tests/fixtures (parent tests).
- `grep -nE '\| None|match .*:$' ...` -> "no 3.10+ syntax".
- Local python is 3.12; no 3.9 interpreter available. `ast.parse(..., feature_version=(3,9))` on script + tests passes.

## Contract concerns
- None. Contract fields emitted exactly as briefed.

## Next
- 01b: implement trace/changed reusing helpers above; replace `test_trace_and_changed_not_implemented_yet` in tests.
