# 1B: index target file per dir

Status: done

## Done
- `skills/poe/scripts/poe_index.py`:
  - new `INDEX_FILE_NAMES = ("CLAUDE.md", "AGENTS.md")`, `NEW_INDEX_FILE_NAME = "AGENTS.md"`
  - new `holds_block(path)` (broken markers count as block), `index_file_name(dir)` (block holder in CLAUDE.md>AGENTS.md order → existing CLAUDE.md → existing AGENTS.md → "AGENTS.md"), `index_file_path(root, rel_dir)`
  - `write_block(directory, ...)`: arg is now a dir; picks file; broken-marker error now prefixed with file path
  - `changed`: root/area block status from selected file; changed-file skip set uses selected files; output key `claude_md` → `index_file`
  - `find_orphan_blocks`: CLAUDE.md and AGENTS.md; skips files that realpath to an index file (AGENTS.md symlink → CLAUDE.md)
  - greenfield ignores `AGENTS.md`
  - module docstring updated
- `tests/test_poe_index.py`: existing write/changed tests switched to `write <dir>` and AGENTS.md defaults; new `IndexFileTest` (9 tests): neither→AGENTS.md created; only CLAUDE.md; only AGENTS.md; block in CLAUDE.md beside AGENTS.md; both no block→CLAUDE.md; block in AGENTS.md beside CLAUDE.md; file path arg → error; changed reads AGENTS.md block + AGENTS.md orphans (incl. root AGENTS.md block beside CLAUDE.md block); symlinked AGENTS.md not orphan. Greenfield test extended with AGENTS.md. Broken-markers test runs for both names, asserts error names file.
- No new fixtures needed (temp dirs).

## Verification
- `python3 -m unittest discover -s tests -q` → Ran 150 tests, OK (baseline 141).
- Smoke: `write <scratch>/proj c.md` → created `<proj>/AGENTS.md`; `write <proj>/AGENTS.md c.md` → `{"error": "not a directory: ..."}` exit 1; `changed . --areas skills tests` → `index_file` keys.

## CLI/output changes 2C must document in INDEXING.md
- Usage line: `write <dir> <content-file> [--commit <sha>]` (was `write <file> ...`). Passing a file path → error `not a directory: <path>`.
- Root write: `write <root> <tmp> --commit <head>` (was `write CLAUDE.md ...`); area: `write <area> <tmp>`.
- `write` JSON `file` = path of file actually written (CLAUDE.md or AGENTS.md); report it per dir.
- Selection per dir: file holding `poe:index` block → existing CLAUDE.md → existing AGENTS.md → create AGENTS.md. Both hold blocks → CLAUDE.md is index, AGENTS.md reported orphan.
- `changed` JSON: `root.claude_md` / `areas[].claude_md` renamed `index_file` (path of the selected file, may not exist yet when block `none`).
- `orphan_blocks` now lists CLAUDE.md and AGENTS.md files; an AGENTS.md symlinked to the index file is not listed.
- Greenfield ignores AGENTS.md as well as CLAUDE.md.
- Broken-marker errors from write/changed now start with the file path (`<file>: poe:index start marker without end marker`).
- INDEXING.md text saying "CLAUDE.md" for index files (lines ~3, 22, 42, 48, 61, 68, 95, 114) → "index file (CLAUDE.md or AGENTS.md)".

## Next
- none (2C: docs)
