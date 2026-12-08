# Indexing method

Procedure for `index` mode: build or refresh the **index** (short root `CLAUDE.md` + one `CLAUDE.md` per **area**, see `poe/docs/GLOSSARY.md`), so an agent knows what the project is and where to look without reading it all.

## Rules

- Writes only between `<!-- poe:index start … -->` / `<!-- poe:index end -->` markers, only via `write`. Text outside the block is never edited.
- Mechanics in the script; workers write prose only. Script (stdlib, JSON to stdout, error → exit 1 + `{"error": …}` on stderr, files untouched):
  ```sh
  python3 "${CLAUDE_SKILL_DIR}/scripts/poe_index.py" scan <root> [--max-files 20] [--max-lines 3000] [--exclude P]...
  python3 "${CLAUDE_SKILL_DIR}/scripts/poe_index.py" trace <root> [--exclude P]...
  python3 "${CLAUDE_SKILL_DIR}/scripts/poe_index.py" changed <root> --areas A [A ...] [--exclude P]...
  python3 "${CLAUDE_SKILL_DIR}/scripts/poe_index.py" write <file> <content-file> [--commit <sha>]
  ```
- `<root>` = cwd. Block text goes to a temp file outside the repo (`mktemp`), then `write <root>/<claude_md> <tmp>`. `write` adds markers + hash; never put markers in the content.
- Script error (e.g. broken markers in a CLAUDE.md) → stop, report file + error; don't hand-fix the file.
- Off-limits paths: collect from project/user `CLAUDE.md`, org and user instructions. Pass each as `--exclude` to `scan`, `trace`, `changed`. Never propose areas under them; never read them; list them in every worker brief. User wants one indexed → ask permission first (AskUserQuestion); granted → drop that `--exclude`.

## Greenfield

1. `scan` → `greenfield: true` → ≤3 AskUserQuestion questions, one per call: purpose, environment + run/test commands, planned layout. Skip any the existing files already answer.
2. Write root block (Root template; map = planned layout, marked planned) via `write CLAUDE.md <tmp> --commit <head>`; omit `--commit` when `head` is null (not git or no commits).
3. Stop. Areas appear on later runs.

## Brownfield

1. `scan` (with `--exclude`s).
2. Areas:
   - Previous areas = dirs in the current root block's area map (none on first run).
   - Proposal = previous areas + `scan` areas not yet in it. Same as previous → no question.
   - Else AskUserQuestion: question lists each area (path, files, lines) + thresholds (`--max-files`, `--max-lines`) + which are new; options `Use these (Recommended)` / `Edit list`. Edit → user gives list or new thresholds in text; new thresholds → re-`scan`, re-propose.
   - No areas → root only.
3. `changed --areas <confirmed list>` (empty list allowed: `--areas` alone).
   - Root and every area `changed: false` → reply "up to date". No workers, no writes. Stop.
4. `trace` once, if any area to build holds notebooks, `.R`, or data/image files.
5. Build each `changed: true` area with one fresh read-only worker (Worker brief below):
   - Deepest first. Areas whose children are all done run in parallel (siblings are independent).
   - Parent after its children, so it cites their one-liners. Unchanged child → its line from the parent's current block.
   - Unchanged area → not rebuilt; its block (and any hand edits) stays as is.
   - Unchanged parent whose child is new, removed, or got a new one-liner → replace only that sub-area line in the parent's current block text, `write` it. No worker.
6. Per worker return: contradictions (below), then `write <claude_md> <tmp>`.
7. Root last, always when anything was written: `write CLAUDE.md <tmp> --commit <head>` (no `--commit` when `head` null).
   - Root `changed: true` → worker (root brief: root-level files, i.e. not under any area, + every area's one-liner).
   - Root unchanged → current block text, area map lines updated as in step 5, old commit line dropped (`write` adds the new one).
8. Reply (below).

Not git, or no/unknown recorded commit → `changed` says `full: true`: everything rebuilt, as first run.
Indexed CLAUDE.md files don't count as changed files (writing or committing the index never triggers a rebuild); their blocks are judged by hash (`clean` / `edited`).

## Worker brief

Worker: built-in read-only `Explore`, or `poe:phase-worker` told it is read-only. Fresh, non-fork. Worker writes nothing; orchestrator writes via `write`.

```
Read-only. Write no files. Return text only.
Area: <path> ("" = root). Parent: <path>.
Template: <Root | Area | Area + Analysis>, from <INDEXING.md path>.
Files (scan slice: under area, not under a child area): <path bytes lines, ...> | <tmp JSON path if long>
Outputs (trace slice, analysis areas): <output -> writer (call), untraced, unresolved_calls>
Child areas: <path: one-liner, ...>
Current CLAUDE.md: <path> | none. Block: none | clean | edited.
Off-limits (never read, never list): <paths>
Rules:
- Read only key files (entry points, configs, READMEs, main modules); skim the rest by name.
- Notebooks: cell sources only, never outputs:
  python3 -c 'import json,sys; [print(c["cell_type"], "".join(c["source"])) for c in json.load(open(sys.argv[1]))["cells"]]' <nb>
- Data files: name + size from the slice; columns from the header only (`head -1` for csv/tsv); never load data.
- Read the whole current CLAUDE.md. Don't repeat user text outside the block.
- Block edited → keep hand edits that still match the code; update the rest.
- User text (inside or outside block) contradicts code → report it; don't resolve it yourself. Inside block: keep the user's text in the draft.
Return:
BLOCK: <block text, no markers, no commit line>
ONE-LINER: <area>: <≤15 words, for the parent's map>
HAND EDITS: kept: <list> | changed: <list, why> | none
CONTRADICTIONS: <"quote" (inside|outside block) | code evidence file:line | index text> | none
```

## Contradictions

- One AskUserQuestion per contradiction, one per call: question = quote + code evidence; header `Conflict`; options `Keep yours` / `Take index`.
- Inside block: keep → leave the draft; take → replace quote with index text.
- Outside block: keep → nothing; take → add index text (the code fact) to the block; reply notes the outside text is stale. Never edit outside text.
- Apply answers to the draft before `write`.

## Root template (≤ ~60 lines)

```
# <Project>: <one line: what it is>
<one paragraph: purpose, users, main inputs/outputs>
## Run / test
<exact commands: environment, run, test>
## Conventions
<style, layout, naming rules an agent must follow>
## Map
- `<area>/`: <one-liner> (has own CLAUDE.md)
- `<small dir or key file>`: <one line>
```

## Area template (≤ ~80 lines)

```
# <area path>: <one line purpose>
## Key files
- `<file>`: <one line>
## Entry points
<scripts, CLIs, main functions, notebooks to start from>
## Where to change things
- <common change>: `<file>` / `<function>`
## Tests
<test files + command>
## Gotchas
<non-obvious behaviour, ordering, slow steps>
## Sub-areas
- `<child>/`: <one-liner> (has own CLAUDE.md)
- `<small dir>/`: <one line>
```

Analysis area (holds notebooks or data) adds the following; so does the root block when root-level files hold notebooks or data:

```
## Notebooks
| notebook | question | inputs | outputs |
## Outputs
| output | written by (nb.ipynb#heading, script.py:line, or untraced) |
## Records
<link poe/docs/ANALYSIS_LOG.md and poe/<slug>/analysis/ records, when present>
```

- `untraced` entries may be raw inputs: list them under inputs if the code reads them; else as `untraced` outputs.
- No paper figure map; the user may add paper labels outside the block.

## Reply

≤ ~8 bullets:
- Areas written (created / replaced) and unchanged.
- Hand edits kept vs changed, per area.
- Contradictions resolved (keep / take); outside text now stale.
- `orphan_blocks`: listed, not touched (user removes them).
- Script failures.
- Logs copied into the active task only if unambiguous (as Note mode); otherwise skipped.
