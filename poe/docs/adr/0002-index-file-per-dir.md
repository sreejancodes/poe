# 0002: Index writes AGENTS.md by default, else the file the dir already has

To serve both Claude Code and Codex, `index` creates `AGENTS.md` where a dir has no instructions file, but writes into an existing `CLAUDE.md`/`AGENTS.md` (the one holding the `poe:index` block first) otherwise. Claude loads `AGENTS.md` only where no `CLAUDE.md` exists; Codex reads `CLAUDE.md` only via `project_doc_fallback_filenames`. Rejected: always `AGENTS.md` (Claude ignores it beside a `CLAUDE.md`), `@AGENTS.md` import (edits user text outside the marker block), writing both files (duplicate content).
