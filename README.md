# poe: phase orchestrator for Claude Code and Codex

A Claude Code and Codex plugin with one skill (`poe`) and one subagent (`phase-worker`). It plans a task, splits it into work units sized for about 100k tokens each, and runs each unit in a fresh-context subagent that keeps file-based progress notes.

Requires Claude Code v2.1.296 or later, or Codex CLI 0.174.0 (the version tested; others may differ). `analyse` also needs `jupyter` (for `nbconvert`) in the task's environment.

## Installation

This repository is both the plugin and its own marketplace. Add the marketplace, then install the plugin:

```sh
claude plugin marketplace add sreejancodes/poe
claude plugin install poe@poe-tools
```

The same commands work inside a session as `/plugin marketplace add sreejancodes/poe` and `/plugin install poe@poe-tools`. Then run `/reload-plugins` or start a new session.

By default the plugin is installed at **user** scope, so it is available in every project. Add `--scope project` to enable it only for the current repository, recorded in `.claude/settings.json`.

### Update and uninstall

Third-party marketplaces do not update automatically. To get the latest version:

```sh
claude plugin marketplace update poe-tools
claude plugin update poe@poe-tools
```

To remove it:

```sh
claude plugin uninstall poe@poe-tools
claude plugin marketplace remove poe-tools
```

### Offering it to everyone on a project

Commit this to the project's `.claude/settings.json`:

```json
{
  "extraKnownMarketplaces": {
    "poe-tools": { "source": { "source": "github", "repo": "sreejancodes/poe" } }
  },
  "enabledPlugins": { "poe@poe-tools": true }
}
```

Once a collaborator trusts the folder, the marketplace is registered for them. They still need to run `claude plugin install poe@poe-tools --scope project` once.

### Codex

Tested with Codex CLI 0.174.0. Add the marketplace, install the plugin, then install the worker agent (Codex plugins cannot ship agents):

```sh
codex plugin marketplace add sreejancodes/poe       # or a local clone: codex plugin marketplace add /path/to/poe
codex plugin add poe@poe-tools
python3 /path/to/poe/skills/poe/scripts/install_codex_agent.py
```

- `/path/to/poe` is a clone of this repository. The script writes `~/.codex/agents/phase-worker.toml` from `agents/phase-worker.md` (`--dest DIR` to write elsewhere) and prints the path. Re-run it after every plugin update.
- Subagents need no feature flag in 0.174. To force the current implementation, add `multi_agent_v2 = true` under `[features]` in `~/.codex/config.toml`, or start `codex --enable multi_agent_v2`.
- To let Codex read existing `CLAUDE.md` files (it reads `AGENTS.md` by default), add this top-level line to `~/.codex/config.toml`, above any `[table]`:

  ```toml
  project_doc_fallback_filenames = ["CLAUDE.md"]
  ```

- Update: `codex plugin marketplace upgrade poe-tools`, `codex plugin add poe@poe-tools`, then re-run the agent script. Remove: `codex plugin remove poe@poe-tools` and `codex plugin marketplace remove poe-tools`.

## Usage

Plugin skills are namespaced, so the command is `/poe:poe`:

```text
/poe:poe plan Build an HPV ORF analysis pipeline with tests and reproducible outputs
/poe:poe grill Build an HPV ORF analysis pipeline with tests and reproducible outputs
/poe:poe grill poe/hpv-orf-analysis/plan.md
/poe:poe split poe/hpv-orf-analysis/plan.md
/poe:poe execute poe/hpv-orf-analysis/plan.md
/poe:poe resume poe/hpv-orf-analysis/plan.md
/poe:poe report poe/hpv-orf-analysis/plan.md
/poe:poe results
/poe:poe analyse poe/hpv-orf-analysis/plan.md
/poe:poe analyse catch-up
/poe:poe note Plotted ORF lengths per genotype in notebooks/hpv-orf-analysis/orfs.ipynb
/poe:poe index
```

Run poe in Codex's Default mode: Plan mode blocks file writes, so poe stops there and asks you to switch. For grill's question dialog in Default mode, start `codex --enable default_mode_request_user_input` (an under-development Codex feature; without it questions come as plain text).

In Codex the command is `$poe`, with the same modes and arguments, e.g. `$poe grill <task>` or `$poe execute poe/hpv-orf-analysis/plan.md`.

- **Plan** writes `plan.md` from what you asked for, keeping the approach simple and the code human-readable, then stops. Review the file, edit it or ask for changes, and repeat until you are happy with it. If it finds open decisions that only you can make, it switches to grill instead of guessing.
- **Grill** interviews you before planning. It asks one question at a time in a dialog (Codex: in plain text unless started with `--enable default_mode_request_user_input`): pick an option (the recommended one comes first), or type your own answer under Other. Each question shows `Q1 of ~N`, an estimate revised as answers add or remove questions. `grill <task>` starts from scratch and writes `plan.md` once you confirm; `grill <plan-path>` questions an existing plan's assumptions and open points and updates it in place. Decisions are added to `plan.md` under `## Decisions` after every answer; project terms and hard-to-reverse decisions go to the shared `poe/docs/`. On an analysis task it also settles the analysis fields, including the first analysis, and the reply ends with the `analyse` command instead of `split` (a task mixing coding and analysis still gets `split`, with a note that `analyse` works after execute).
- **Split** takes the reviewed `plan.md` and splits it into phases and work units, each sized for one subagent at roughly 100k tokens. It then stops for approval.
- **Execute** hands each work unit to a fresh `poe:phase-worker` subagent (Codex: a `phase-worker` agent, not forked from the orchestrator), which writes progress notes as it works. The orchestrator verifies each unit before moving on.
- **Resume** uses the status file and progress notes to continue safely.
- **Report** copies the session's logs and (re)builds `report.html`, a step-by-step view of what the orchestrator and each worker did. Execute and resume also build it automatically at the end, after `summary.md` and the log copy; if the build fails, the reply says so and the task carries on.
- **Results** (re)builds the results page `poe/docs/all_analysis.html`: every analysis result in the project, grouped by task and thread, with figures inline. See [Analysis](#analysis).
- **Analyse** runs data analyses one at a time in a Jupyter notebook; you pick each next one. With no plan, or a plan missing analysis fields, it asks you the open decisions first instead of guessing. See [Analysis](#analysis).
- **Analyse catch-up** finds notebook cells poe did not write and logs them, with your confirmation.
- **Note** logs analysis you did yourself, in your own words.
- **Index** writes index files (`AGENTS.md`, or an existing `CLAUDE.md`) that tell an agent what the project is and where to look, without reading all of it. See [Index](#index).

Use `plan` when the task is clear. Use `grill` when you want to be interviewed, or to challenge a draft plan.

Output is deliberately terse: replies point to files instead of repeating them, and plan and split replies end with the next command to paste.

### Switching harness

All state lives in files under `poe/<task-slug>/`, so a task can move between Codex and Claude Code in the same directory. For example, grill and split in Codex, then execute in Claude Code:

```text
$poe grill Build an HPV ORF analysis pipeline with tests and reproducible outputs    # Codex
$poe split poe/hpv-orf-analysis/plan.md                                              # Codex
/poe:poe execute poe/hpv-orf-analysis/plan.md                                        # Claude Code
```

Each session copies its own logs into `logs/`, and `report.html` shows the harness and model of each session.

## Analysis

One task can hold both coding and analysis. Use `plan`, `split` and `execute` to build tools and `analyse` to explore data; switch by running the other mode on the same `plan.md`. Phases and analyses share `status.md` and `report.html`.

- **Start**: `/poe:poe analyse <task>`. Without a plan, it writes a short `plan.md` (question, data paths, notebook/output path, environment and how to call `jupyter`, first analysis) and stops for review; if there are decisions only you can make, it grills you first instead of guessing. Then run `/poe:poe analyse poe/<task-slug>/plan.md`. `/poe:poe grill <task>` on an analysis task gives the same plan.
- **Existing plan**: `analyse <plan-path>` on a plan missing any of those fields looks up the facts (data location, environment, `jupyter`), asks you the rest as grill does, writes them into `plan.md` and carries on. The first analysis run is the plan's `First analysis`; later ones are your pick.
- **Each analysis**: a fresh worker adds cells under a heading `## NN: <question>`, runs the notebook headless (`jupyter nbconvert --to notebook --execute --inplace`), writes a record `poe/<task-slug>/analysis/NN-name.md` and appends an entry to `poe/docs/ANALYSIS_LOG.md`. It proposes 2-3 next analyses; pick one or say done. Done writes `summary.md`, copies logs and builds the report, as execute does. `NN` continues across runs.
- **Notebook rules**: cells poe writes are tagged `poe:<task-slug>/<NN>` in cell metadata. New cells go into the existing notebook; a new notebook is started only when a full re-run takes over ~5 min or the topic changes, and the record says why. Failed attempts are removed from the notebook and described in the record. Notebooks, figures and intermediates live in the project path from `plan.md`, not under `poe/`. Figures are paper-panel-ready: a setup cell at the notebook top sets Arial 7 pt and editable SVG text (`svg.fonttype: none`), plots are saved as `.svg` only (no PNG) at 4x3 in by default (≤3.5 in wide for small/square, ≤7.2 in for multi-panel, never larger), and dense artists are rasterized.
- **Open notebooks**: `--inplace` rewrites the file, so save your edits before an analysis runs. The worker stops with a warning if the notebook was saved by someone else after it read it.
- **Results page**: `poe/docs/all_analysis.html` shows every analysis result (poe and untracked) in one page, built from the log and records: a section per task, each analysis nested under the one it follows, figures named in records shown inline, the latest marked. Not a chronology (that is the log) and not an agent-activity report (that is `report.html`). Rebuilt after every analysis, `note` and catch-up; `results` rebuilds it on demand. If the build fails, the reply says so and the task carries on.
- **Analysis log**: `poe/docs/ANALYSIS_LOG.md` is one chronology for the whole project, across tasks, meant for writing up. Each entry gives the date, question, a one-line result, who did it (poe, user, other agent) and links.
- **Untracked work** (analysis done outside poe, by you or another agent) shows up as untagged code cells. Every `analyse` run starts with a catch-up check (`analyse catch-up` runs it alone): for each group of adjacent untagged cells it drafts a `manual` log entry, asks you to confirm or fix it, appends it and tags the cells `poe:manual` so they are not asked about again. `note <text>` logs such work directly in your words. Entries get `Follows: <task-slug>/NN` when the cells sit right after a poe analysis's cells or you name it, so the results page shows them in context; otherwise they go under the task whose notebook they are in, or under "Untracked work".
- **Well-defined analyses** can also be planned as work units in `split`/`execute`; the worker follows the same notebook rules and writes a record and log entry. Units that write the log run one at a time.
- `report.html` shows analysis records as text; notebooks and figures are not embedded (the results page shows figures).
- **Figure paths** in records and log `Links` are relative to the directory the session was started in; the results page links them relative to `poe/docs/`, so moving figures breaks them.

Record, log entry and notebook rules in full: [`skills/poe/SKILL.md`](skills/poe/SKILL.md).

## Index

`/poe:poe index` builds the **index**: a short root index file (what the project is, how to run and test it, conventions, one line per area) plus one per **area**, a directory too big to read whole (default over ~20 files or ~3k lines, checked at every depth). Smaller directories are described in their parent's file. Works on code and analysis folders.

- **Index file**: per directory, the file already holding a poe block; else an existing `CLAUDE.md`; else an existing `AGENTS.md`; else a new `AGENTS.md`. Existing `CLAUDE.md` indexes stay where they are.
- **Areas**: proposed from file counts and sizes, with the thresholds shown; you confirm or edit the list before anything is written. Asked again only when the list changes.
- **Markers**: poe writes only between `<!-- poe:index start hash=… -->` and `<!-- poe:index end -->`, appending the block if the file has none. Text outside the block is never changed.
- **Incremental**: the root block records the git commit it was built at. Re-running rebuilds only areas changed since then (committed, uncommitted or new files); no changes → "up to date", nothing written. Not a git repo → full rebuild every run. Nothing refreshes it automatically; re-run when you want it current.
- **Hand edits**: you can edit inside the block. Each block stores a hash, so poe sees the edit; when that area is rebuilt, edits that still match the code are kept and the rest updated, and the reply lists edits kept vs changed. Where your text (inside or outside the block) contradicts the code, poe asks once per contradiction: keep yours or take the index. Areas whose code has not changed are not rebuilt, so their edits stay as they are.
- **Analysis folders**: each notebook with its question, inputs and outputs; each output (figure, table, intermediate) with the notebook heading or script line that saves it, found by searching save calls. Paths it cannot resolve are shown as `untraced`. Data files are described by name, size and columns only, never read in full. Links `poe/docs/ANALYSIS_LOG.md` and analysis records when present. No paper figure map; add paper labels outside the block if you want them.
- **Greenfield** (empty or near-empty repo): asks up to three questions (purpose, environment and run commands, planned layout) and writes the root block only. Areas appear on later runs.
- **Off-limits paths** from your `CLAUDE.md`/`AGENTS.md` or instructions are never read; areas under them need your permission.
- **Stale blocks**: a poe block in a directory no longer listed as an area is reported, not deleted.
- **Loading**: Claude Code loads a nested `CLAUDE.md` only when the agent works in that subtree, so area detail costs context only when needed. Codex reads `AGENTS.md` (plus `CLAUDE.md` with `project_doc_fallback_filenames`, see [Codex](#codex)). Claude Code (2.1.339) loads `AGENTS.md` where a dir has no `CLAUDE.md`, which is the only place poe creates one. This depends on each harness's behaviour; the files are plain Markdown and readable either way.
- Separate from Claude Code's built-in `/init`, which it does not use or change.

Procedure, worker brief and templates: [`skills/poe/INDEXING.md`](skills/poe/INDEXING.md).

## Files

Everything for one task is written under `poe/<task-slug>/` in the directory where the session was started. `poe/` is created if it does not exist. `poe/docs/` is shared across tasks, so `docs` is not used as a task slug.

```
poe/docs/              shared across tasks, written by grill, analyse, note and results, created when first needed
  GLOSSARY.md          project terms
  adr/NNNN-slug.md     architecture decision records
  ANALYSIS_LOG.md      project-wide analysis log, date order, all tasks
  all_analysis.html    results page: every analysis result, project-wide, script-built
poe/<task-slug>/
  plan.md              what will be built and why
  phases/NN-name.md    one brief per phase, listing its work units
  analysis/NN-name.md  one record per analysis
  status.md            state of every phase and unit
  progress/NN-unit.md  running notes written by each worker
  summary.md           execution summary, written at the end of execute/resume
  report.html          step-by-step report built from the files above and logs/
  logs/<session-id>/   copies of each session's Claude Code transcripts or Codex rollouts (.jsonl), including worker subagents
```

Commit all of `poe/`, including `logs/` and `report.html`. Together with the plan, briefs and progress notes, the transcripts are what make an agentic workflow reproducible: anyone can see what was asked, what each agent did and why. The copied logs contain the full conversation, including file contents and command output, and so does `report.html`. Check them for secrets or data that must not leave the machine before pushing, and add only those paths to `.gitignore` if needed. Do not ignore all of `poe/`, so that `poe/docs/` stays in git.

To build the report by hand, without a Claude Code session (needs Python 3.9 or later, standard library only):

```sh
python3 <plugin>/skills/poe/scripts/poe_report.py poe/<task-slug>
```

`<plugin>` is this repository, or the installed plugin directory. The script writes `poe/<task-slug>/report.html` and prints its path. It is a single HTML file with no external resources, so it opens offline. Codex sessions show cost as unknown: rollouts record tokens, not cost.

The results page by hand, from the directory that holds `poe/`:

```sh
python3 <plugin>/skills/poe/scripts/poe_results.py .
```

It writes `poe/docs/all_analysis.html` (overwriting it) and prints its path. Same format as the report: one HTML file, inline CSS, no JavaScript; figures are linked files, not embedded.

Tasks created by older versions in `plans/` can be moved with `mv plans/<slug> poe/<slug>`.

`index` writes nothing under `poe/`: its blocks live in index files (`AGENTS.md` or `CLAUDE.md`) at the root and in each area directory. Commit them with the code.

## Thinking text in the report

The report can only show thinking that Claude Code recorded in its transcripts. By default it records none, so each thinking step reads "thinking text not recorded". The overview and each transcript's totals show "thinking recorded: N of M blocks", so you can see whether it was on for a run.

To record it:

- Interactive sessions: set `"showThinkingSummaries": true` in `~/.claude/settings.json` (all projects) or in the project's `.claude/settings.json`. This also shows the summaries in the terminal. Workers are expected to inherit the setting from the session that starts them.
- Headless `claude -p` ignores that setting. Pass the flag instead: `claude -p --thinking-display summarized "..."`.

The recorded text is a summary of the reasoning, not the raw reasoning. Sessions that ran without it cannot be filled in later.

Steps labelled "narration" are short progress updates Claude Code writes alongside thinking; they are shown as they are and not counted as thinking.

## Context settings

The 100k figure is a soft target, not a hard cap. A worker nearing it finishes the step it is in the middle of, updates its progress notes, and returns. The orchestrator then starts a fresh worker from those notes.

`phase-worker` sets `autoCompactWindow: 150000`. This is a backstop above the target, so that automatic compaction does not interrupt a step at exactly 100k. It does not cap cumulative usage. Older Claude Code versions ignore the setting without warning.

The `CLAUDE_CODE_AUTO_COMPACT_WINDOW` environment variable takes precedence over a subagent's `autoCompactWindow`. Setting it to 100000 would make workers compact at 100k regardless, so leave it unset or set it above the target.

Codex has no equivalent setting; its `phase-worker` agent uses Codex's own compaction.

## Repository layout

```
.claude-plugin/plugin.json        plugin manifest
.claude-plugin/marketplace.json   marketplace listing this repo as the plugin source
.codex-plugin/plugin.json         Codex plugin manifest
.agents/plugins/marketplace.json  Codex marketplace listing this repo as the plugin source
skills/poe/SKILL.md               the /poe:poe orchestrator skill
skills/poe/GRILLING.md            the interview method used by grill
skills/poe/INDEXING.md            the procedure and templates used by index
skills/poe/scripts/poe_report.py  builds report.html for a task
skills/poe/scripts/poe_results.py builds the results page poe/docs/all_analysis.html
skills/poe/scripts/poe_index.py   index mechanics: scan, trace, changed areas, marker-block write
skills/poe/scripts/install_codex_agent.py  writes the Codex phase-worker agent TOML
agents/phase-worker.md            the worker subagent
```

To try local changes without installing: `claude --plugin-dir /path/to/this/repo`.

## References

- https://code.claude.com/docs/en/plugins
- https://code.claude.com/docs/en/skills
- https://code.claude.com/docs/en/sub-agents
- https://developers.openai.com/codex/plugins/build
- Grill mode adapts the grilling and domain-modeling method from Matt Pocock's skills, https://github.com/mattpocock/skills (MIT, © 2026 Matt Pocock).
