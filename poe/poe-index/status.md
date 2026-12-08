# Status: poe-index

Plan: `poe/poe-index/plan.md`: executed; all units done.

| Phase | Unit | Description | Depends on | Parallel with | Status |
|---|---|---|---|---|---|
| 01 script | 01a | `poe_index.py` skeleton, `scan`, `write` + tests/fixtures | — | 02a | done |
| 01 script | 01b | `trace`, `changed` + tests, analysis fixture | 01a | — | done |
| 01 script | 01c | review fixes (8 findings) | 01b | 03a read-only workers | done |
| 02 docs | 02a | `INDEXING.md`, SKILL.md `index` mode, README | CLI contract (01-script.md) | 01a | done (gaps → Decisions) |
| 03 e2e | 03a | Orchestrator runs index on scratch copies; check acceptance criteria | 01b, 01c, 02a | — | done (step 8 optional, not run) |

## Decisions

- CLI contract fixed in `phases/01-script.md` so 02a can run alongside 01a.
- Added `--exclude` (off-limits paths, org rule) and `changed --areas` (user-confirmed list) and `orphan_blocks` (reported only): needed to meet plan Assumptions; no other additions.
- After 02a (user, 2026-11-25): orphan blocks don't mark root changed; hash excludes commit line, commit-only rewrite keeps stored hash. Contract + plan Assumptions amended.
- 02a open gaps (accepted): no `changed` field lists existing area blocks → INDEXING.md reads prior areas from root map lines.
- 01b: indexed CLAUDE.md files excluded from changed-file detection (else re-run rebuilds all); INDEXING.md + contract note added.
- 03a fixes (orchestrator): `changed --areas` accepts empty list (+test); INDEXING.md root block gets analysis tables when root holds notebooks/data; `changed` empty-list note.
- 03a run by orchestrator (needs AskUserQuestion + worker dispatch).

## Next action

Optional: user OK → run index on this repo for real (03a step 8). Then commit when asked.
