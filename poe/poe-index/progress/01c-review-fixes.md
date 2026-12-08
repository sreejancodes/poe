# 01c: review fixes

## Status
done

## Done so far
- Read brief (01-script.md "Unit 01c"), 01b notes, poe_index.py, tests.
- Baseline: 43 tests OK. Baseline trace output saved: scratchpad trace_before.json (compare after).

- Fix 1 done: `resolve_commit()`; write_block checks parent dir first, then resolves `--commit` (cwd=file's parent). Tests: fake shas replaced by real ones via new `TempDirTest.git_commits(n)` (skips w/o git) or hand-written blocks (`clean_block_with_commit` helper) for 0*40 / non-git abc123 in changed tests. New: test_commit_revision_is_stored_as_full_sha (HEAD + 7-char abbrev), test_unresolvable_commit_is_an_error_and_file_unchanged, WriteTest.test_commit_outside_git_is_an_error.
- Fix 8 done: commit-only branch sets result hash = existing["hash"] (None when absent). Asserts added in test_hand_edited_block_stays_edited, test_block_without_hash_keeps_no_hash.
- After 1+8: 46 tests OK.
- Fix 2 done: new `root_excludes(root_arg, root, paths)` used in main for scan/trace/changed; abs path under root (as given via Path.absolute or resolved) → relative; abs outside root → dropped. `normalise_exclude` kept (still used for areas). Test ScanFilesTest.test_absolute_exclude_is_made_relative_to_root (both spellings, "/src" drops nothing, trace abs exclude). 47 OK.
- Fix 3 done: `is_git_work_tree` also requires `git check-ignore -q .` to fail (affects scan/trace/changed). Test test_gitignored_root_is_walked_as_not_git (fails w/o fix: "True is not false"). 48 OK.
- Fix 4 done: listing uses os.path.isfile (git + walk; walk now skips non-regular/dangling); count_lines read OSError → None; describe_files stat OSError → skip entry (race only); notebook/script/orphan reads catch OSError; resolve_output os.path.isfile. Test test_dangling_symlink_and_unreadable_files_do_not_crash (walk + git; chmod 000 .py/.ipynb/CLAUDE.md; skip if root uid). Without fix: exit 1 ENOENT gone.py. 49 OK.
- Fixes 5/6/7 done:
  - 5: new `path_argument(call, args)`: path keyword (PATH_KEYWORDS, + `excel_writer`) else positional index 1 for `SECOND_POSITIONAL_PATH_CALLS` = {write.csv, write_csv, saveRDS, pickle.dump}, else 0; `literal_path` returns that arg's literal or None (no fall-through). pickle.dump: path arg must be `open(...)`, then open's path arg via `path_argument("open", ...)`.
  - 6: new `has_comment(line_prefix)`: `#` only outside quotes.
  - 7: `call_arguments` accumulates chars; `#` outside quotes skips to end of line (comment text dropped from args).
  - Tests (TraceCallsTest): test_path_is_the_path_argument_only (to_excel(writer,"Sheet1") unresolved, R 2nd positional, keyword-first R, pickle non-open/non-literal open), test_hash_inside_string_is_not_a_comment, test_comment_inside_multiline_call_is_skipped ("don't crop" repro + R comment with quotes/comma). Without fix: all 3 FAIL. 52 OK.
- Module docstring: --commit resolution, reported hash = stored, abs exclude, ignored root walked.
- Negative checks done by copying pre-fix script from scratchpad (poe_index_before{3,4}.py) and restoring; script untracked so no git stash.

## Plan per fix
1. write --commit: resolve via `git rev-parse --verify --quiet <rev>^{commit}` cwd=file's parent; fail → exit 1. Tests using fake shas (aaa111, deadbeef, abc123, 0*40) must move to a real git repo or hand-write blocks.
2. abs --exclude → rel to root (resolved root or as given); outside root → dropped.
3. list_files/changed: git only if work tree and `git check-ignore -q .` fails.
4. walk: skip non-regular (os.path.isfile); git listing os.path.isfile (Path.is_file raises on EACCES); count_lines read error → None; trace read OSError → skip.
5. literal_path: path arg = keyword in PATH_KEYWORDS or positional N (1 for write.csv/write_csv/saveRDS/pickle.dump, else 0); non-literal → unresolved.
6. comment detection: `#` outside quotes only.
7. call_arguments: skip `#...\n` comments outside quotes (also drops comment text from args).
8. write result hash = stored start-marker hash (null if none).

## Files changed
- skills/poe/scripts/poe_index.py
- tests/test_poe_index.py

## Verify (real output, abbreviated)
- `python3 -m unittest tests.test_poe_index -v` → Ran 52 tests ... OK (no skips)
- `python3 -m unittest discover tests` → Ran 140 tests ... OK
- `/usr/bin/python3 -m unittest tests.test_poe_index` (Python 3.9.6) → Ran 52 tests ... OK
- `python3 skills/poe/scripts/poe_index.py trace tests/fixtures/index/analysis` → `diff` vs pre-01c output: identical
- 3.10-syntax grep → "no 3.10+ syntax"
- `scan .` → git true, head 1c34dee...; `changed . --areas skills tests` → recorded null, full true

## Decisions
- describe_files: stat failure after listing (race) → entry skipped rather than bytes=0 (contract keeps bytes int); read failure → lines null.
- Absolute exclude equal to the root itself → dropped (not "exclude everything").
- write: parent-dir check moved before commit resolution (same error message); commit resolved even for `unchanged` path.
- Contract change: `write` `hash` may be null (stored start marker without hash, commit-only rewrite) per brief item 8; `--commit` now must resolve in git (fake shas rejected).
- Some write tests now need git (skip via `git_commits` helper when git missing).

## Next
None; unit done. 03a writes may proceed.
