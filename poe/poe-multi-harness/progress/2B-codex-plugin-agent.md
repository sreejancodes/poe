# 2B: Codex plugin + phase-worker agent generator — progress
Status: done
## Done
- Read brief 2B, plan, codex-facts F1/F2, phase-worker.md, .claude-plugin/*.
- Created `.codex-plugin/plugin.json` (name poe, version 0.1.0, description/author/repository copied from .claude-plugin, `"skills": "./skills/"`).
- Created `.agents/plugins/marketplace.json` (name poe-tools, one plugin poe, `source: {"source":"local","path":"./"}`, policy AVAILABLE/ON_INSTALL, category Productivity). Shape copied from installed curated marketplace `~/.codex/.tmp/plugins/.agents/plugins/marketplace.json` (read-only).
- Created `skills/poe/scripts/install_codex_agent.py` (stdlib, py3.9-compatible): reads `<repo>/agents/phase-worker.md` (path = script parents[3]), writes `<dest>/phase-worker.toml` with name, description (basic strings), developer_instructions (multi-line basic string, all `\` and `"` escaped, control chars escaped). Body = text after frontmatter, `.strip()`ed. `--dest DIR` (default `~/.codex/agents`), mkdir -p, overwrite, prints path.
- Created `tests/test_install_codex_agent.py`: 4 tests (valid TOML + keys == frontmatter/body; re-run overwrites stale file; special chars incl `"""`, `'''`, backslashes, trailing quote, tab, control char round-trip; missing frontmatter -> ValueError).
## Decisions
- Python is 3.9.6 (no tomllib); tomli in user site. Tests use tomllib, else tomli, else skip class.
- phase-worker.md frontmatter: name, description, autoCompactWindow. No model key; autoCompactWindow has no Codex equivalent -> only the 3 required keys.
- Marketplace needed (F2). `path: "./"` = repo root (marketplace root = dir holding `.agents/`). *Unverified*: whether Codex accepts `./` (root itself) vs a subdir; check during manual e2e.
- `version` 0.1.0 chosen (Claude plugin.json has none; Codex minimal set includes it).
## Verification
- `python3 -m unittest discover -s tests -q` -> Ran 154 tests, OK (baseline 150 + 4).
- JSON load of both files OK.
- Sample run to scratchpad: `python3 skills/poe/scripts/install_codex_agent.py --dest <scratch>/agents` -> printed path, TOML ok. Real ~/.codex not written.
## Install commands for README (3A)
```sh
# from a clone of the repo (or use owner/repo form: codex plugin marketplace add sreejancodes/poe)
codex plugin marketplace add /path/to/poe
codex plugin add poe@poe-tools
python3 /path/to/poe/skills/poe/scripts/install_codex_agent.py   # writes ~/.codex/agents/phase-worker.toml; re-run after plugin updates
```
Plus `project_doc_fallback_filenames = ["CLAUDE.md"]` in `~/.codex/config.toml` (from plan; not this unit).
## Next
- None for 2B. Manual e2e (phase 3/4) should confirm `codex plugin marketplace add` accepts `path: "./"` and that spawn_agent lists role `phase-worker`.
