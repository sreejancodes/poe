# Codex 0.174.0 facts (unit 1A)

Pinned for `poe-multi-harness`. Codex CLI 0.174.0 (`codex --version`), macOS arm64.

Source keys used below:
- **docs**: web docs (pages named inline). `developers.openai.com/codex/{subagents,skills}` redirect to `learn.chatgpt.com/docs/...`.
- **bin**: `strings` of the 0.174.0 binary (error messages, serde field names, default config dump).
- **help**: `codex <cmd> --help` output.
- **rollouts**: read-only shape inspection of local 0.174 rollout files (keys only, no values copied).
- **sqlite**: read-only schema of `~/.codex/state_5.sqlite`.
- **migrator**: bundled `migrate-to-codex` skill scripts under `~/.codex/vendor_imports/skills/skills/.curated/migrate-to-codex/`.

No `codex exec` was run. It would write a rollout into `~/.codex/sessions`, which the brief forbids. Facts marked *static* are backed only by docs or binary evidence, not a live run.

---

## 1. Custom agent TOML

- **Location** (docs: learn.chatgpt.com/docs/agent-configuration/subagents; migrator `common.py`: `CODEX_AGENTS_ROOT = .codex/agents`):
  - Personal: `~/.codex/agents/<name>.toml`.
  - Project: `<repo>/.codex/agents/<name>.toml`.
  - One agent per file.
- **Required keys** (docs; bin errors: "agent role file at … must define a non-empty `name`", "must define `developer_instructions`", "developer_instructions cannot be blank"; migrator `agents.py` validates the same three):
  - `name` (string).
    - This is the role id, and it is the source of truth: the file name is not.
    - A custom `name` equal to a built-in (`default`, `worker`, `explorer`) overrides that built-in.
  - `description` (string). Shown to the parent model in the role list.
  - `developer_instructions` (string). The system/developer prompt for the child.
- **Optional keys** (docs, bin):
  - `nickname_candidates`: a list of strings. Each uses ASCII letters, digits, spaces, `-`, or `_`. No duplicates, no blanks.
  - `model`, `model_reasoning_effort`, `model_reasoning_summary`, `model_verbosity`.
  - `[skills] config`, plus `[features]` toggles.
  - Per docs, `sandbox_mode`, `approval_policy`, `model_provider`, and `mcp_servers` are inherited from the parent session and are not reliably overridable per agent. The migrator still writes `sandbox_mode`; it is harmless but do not rely on it.
- **Alternative inline form in config.toml** (bin `AgentRoleToml`):
  ```toml
  [agents.phase-worker]
  description = "..."
  config_file = "agents/phase-worker.toml"  # path to a TOML with developer_instructions etc.
  nickname_candidates = ["Ada", "Lin"]
  ```
- **`[agents]` table keys** (bin, docs):
  - `enabled` (default true).
  - `max_concurrent_threads_per_session` (legacy `max_threads`).
  - `max_depth`.
  - `default_subagent_model`, `default_subagent_reasoning_effort`.
  - `job_max_runtime_seconds`, `interrupt_message`.
- **spawn_agent → TOML mapping:**
  - The `agent_type` argument of `spawn_agent` is matched against the TOML `name`.
  - The tool description lists "Available roles:" from built-ins plus custom files.
  - V1 args (bin): `message`, `agent_type`, `model`, `reasoning_effort`, `service_tier`, `fork_context`, and similar.
  - V2 args (bin, rollouts): `task_name` (req), `message` (req), `fork_turns` (`"all"`|`"none"`, default `all`), `model`, `reasoning_effort`, and `agent_type` when roles exist.
  - The rollouts came from a session with no custom roles, and that v2 schema had no `agent_type`.
  - bin: "Full-history forked agents inherit the parent agent type; omit agent_type, or spawn without a full-history fork". Therefore:
    - **Pass `fork_turns: "none"` together with `agent_type`.**
    - In v1, use `fork_context: false`.
  - *Static*: no rollout with a custom role was available, so the exact v2 schema with roles installed has not been observed.

## 2. Plugin

- **Manifest** (docs: developers.openai.com/codex/plugins/build; installed curated plugins under `~/.codex/.tmp/plugins/plugins/*/`):
  - Path: `<plugin>/.codex-plugin/plugin.json`.
    - Docs also allow a root `plugin.json` with an `extensions.com.openai` block.
    - `.codex-plugin/plugin.json` is the form every installed plugin uses, and the docs call it a compatibility fallback.
  - Keys observed:
    - `name`, `version`, `description`, `author{name,url}`, `homepage`, `repository`, `license`, `keywords[]`.
    - `skills` (path, e.g. `"./skills/"`), `apps` (e.g. `"./.app.json"`), `mcpServers`.
    - `interface{displayName, shortDescription, longDescription, developerName, category, capabilities[], websiteURL, privacyPolicyURL, termsOfServiceURL, defaultPrompt, brandColor, composerIcon, logo, logoDark, screenshots[]}`.
  - Minimal working set: `name`, `version`, `description`, `skills`.
  - Plugins do **not** ship custom agent TOMLs. A plugin `agents/` dir holds only `openai.yaml` UI metadata, so agent TOMLs must be installed to `~/.codex/agents/` or `.codex/agents/` separately.
- **Marketplace: needed.** Every documented install path goes through a marketplace (docs, help).
  - Locations (docs):
    - Repo: `<repo>/.agents/plugins/marketplace.json`, or legacy `<repo>/.claude-plugin/marketplace.json`.
    - Personal: `~/.agents/plugins/marketplace.json`.
  - Format (docs):
    ```json
    {"name": "poe-tools",
     "interface": {"displayName": "poe tools"},
     "plugins": [{"name": "poe",
                  "source": {"source": "local", "path": "./plugins/poe"},
                  "policy": {"installation": "AVAILABLE", "authentication": "ON_INSTALL"},
                  "category": "Productivity"}]}
    ```
  - `source.path` is relative, starts with `./`, and must stay inside the marketplace root.
  - Note that the existing Claude `.claude-plugin/marketplace.json` uses `"source": "./"` (a string). Codex wants the object form, so a separate `.agents/plugins/marketplace.json` is safer.
- **Install commands** (help):
  - `codex plugin marketplace add <local-path | owner/repo[@ref] | git-url>` (flags `--ref`, `--sparse`).
  - `codex plugin add <plugin>@<marketplace>` (or `-m <marketplace>`).
  - Also `codex plugin list`, `codex plugin remove`, `codex plugin marketplace list`.
  - `codex plugin list` needs network and hung offline.

## 3. How a session learns its own id

- The env var **`CODEX_THREAD_ID`** is exported into shell-tool commands (bin: env allow-list string `CODEX_THREAD_ID … PWD OLDPWD`).
- rollouts: in 0.174, `session_meta.payload.id`, `session_meta.payload.session_id`, every `thread_id` field, and the uuid in the rollout filename are all equal.
- Method:
  ```sh
  ls ~/.codex/sessions/*/*/*/rollout-*-"$CODEX_THREAD_ID".jsonl
  ```
- Fallback when the var is unset: the newest `~/.codex/sessions/**/rollout-*.jsonl` whose first-line `session_meta.payload.cwd` equals `$PWD`.
- `~/.codex/session_index.jsonl` has only `id`, `thread_name`, and `updated_at` (no cwd), so it is not useful.
- `CODEX_SESSION_ID` also appears in bin, but its context is unclear. Do not rely on it.
- *Static*: not verified with a live run.

## 4. Rollout schema (0.174)

- Path: `~/.codex/sessions/YYYY/MM/DD/rollout-<YYYY-MM-DDTHH-MM-SS>-<uuid>.jsonl`.
- Line envelope: `{"timestamp", "type", "payload", "ordinal"}`. `response_item` lines also carry `metadata`.
- **`session_meta`** (first line):
  - Fields: `id`, `session_id`, `timestamp`, `cwd`, `originator`, `cli_version`, `source`, `thread_source`, `model_provider`, `history_mode`, `runtime_workspace_roots`, `context_window`, `base_instructions{text,provenance}`.
  - Optional: `forked_from_id`, `multi_agent_version`.
  - Older versions also have `git` and `dynamic_tools`.
  - **Parsers must ignore and never copy** every `creator_*` field, the `*_scoped` flag, and `base_instructions`.
- **`turn_context`**: `turn_id`, `root_turn_id`, `cwd`, `model`, `effort`, `summary`, `approval_policy`, `sandbox_policy`, `multi_agent_version`, and more.
- **`world_state`**: `payload.state.*` holds context blocks (host skills list, multi-agent mode `explicitRequestOnly`, …).
- **`response_item`**, keyed by `payload.type`:
  - `message`: `role` user|developer|assistant; `content[]` of `input_text`/`output_text` with `text`; assistant may have `phase` commentary|final_answer.
  - `reasoning`: `summary[]` of `summary_text`, plus `encrypted_content`.
  - `function_call`: `name`, `arguments` (JSON string), `call_id`; optional `namespace`.
  - `function_call_output`: `call_id`, `output`.
  - `custom_tool_call`: `name`, `input`, `call_id`, `status`. In 0.174 the main tool is `exec` (JS code mode), which nests shell and collab calls inside the JS input.
  - `custom_tool_call_output`: `call_id`, `output[]` of `input_text`/`input_image`.
  - Also `web_search_call`, `additional_tools`, `configuration_update`.
- **`event_msg`**, keyed by `payload.type`:
  - `task_started`: `turn_id`, `collaboration_mode_kind`, `model_context_window`.
  - `task_complete`: `turn_id`, `last_agent_message`, `duration_ms`.
  - `turn_aborted`.
  - `token_count`: `info.total_token_usage` and `info.last_token_usage`, each `{input_tokens, cached_input_tokens, cache_write_input_tokens, output_tokens, reasoning_output_tokens, total_tokens}`, plus `info.model_context_window`. Ignore `rate_limits`, which holds plan info.
  - `item_completed`: `item.type` is one of CommandExecution|AgentMessage|Reasoning|UserMessage|FileChange|ImageView|…
  - `thread_settings_applied`.
  - Older versions: `user_message`, `agent_message`, `exec_command_end`, `patch_apply_end`, `thread_name_updated`.
  - Collab events (bin) include CollabAgentSpawnBegin/End, with `new_thread_id`, `new_agent_nickname`, and `new_agent_role`.
- **`token_usage_record`** (new in 0.174): `model`, `response_id`, `session_id`, `thread_id`, `turn_id`, `root_turn_id`, `usage`, `turn_token_usage`, `thread_token_usage`.
- **No cost field anywhere.** Cost must be computed from tokens.

## 5. Subagent rollouts and parent linkage

- **Where:** child threads are separate threads with their own rollout files.
  - sqlite: `threads.rollout_path` holds a path per thread, and `thread_spawn_edges` holds the links.
  - They are expected in the same `~/.codex/sessions/YYYY/MM/DD/` tree.
  - *Static*: there were no local subagent rollouts (0 rows in `thread_spawn_edges`).
- **Child → parent:**
  - The child's `session_meta.payload.source` is the `subagent` variant (bin enum `SessionSource` cli|vscode|exec|appServer|custom|subAgent).
  - The `SubAgentSource::ThreadSpawn` variant has fields `parent_thread_id`, `depth`, `agent_path`, `agent_nickname`, `agent_role`.
  - Other variants: `review`, `compact`, `memory_consolidation`, `other`.
  - Expected JSON:
    ```json
    "source": {"subagent": {"thread_spawn": {"parent_thread_id": "<uuid>", "depth": 1, "agent_path": "...", "agent_nickname": "...", "agent_role": "phase-worker"}}}
    ```
  - The exact JSON casing is inferred from serde names. Parsers should match keys case-insensitively and accept `subagent`/`subAgent` and `thread_spawn`/`threadSpawn`.
- **Parent → child:**
  - `~/.codex/state_5.sqlite` table `thread_spawn_edges(parent_thread_id, child_thread_id PRIMARY KEY, status)`.
  - Table `threads` has `rollout_path`, `agent_role`, `agent_nickname`, `agent_path`, `source`, `thread_source`.
  - The parent's rollout also records the spawn call output and the CollabAgentSpawnEnd `new_thread_id`.
- **Recommended discovery** (no sqlite dependency): scan the sessions tree for rollouts whose first line has `source.subagent.thread_spawn.parent_thread_id == <parent id>`.

## 6. Question / user-input tool

- Name: **`request_user_input`** (also `request_user_input_async`), in namespace `functions` (rollouts tool list, bin).
- Args: `questions[]`, 1–3 items. Each item is `{id, header (≤12 chars), question, options[2–3]{label, description}}`. The client adds an "Other" free-text choice.
- Modes:
  - The description says it is only available in **Plan** mode. bin has "request_user_input is unavailable in <mode>".
  - The feature `default_mode_request_user_input` is under development and defaults to false. It enables the tool in Default mode.
  - Collaboration mode kinds: plan|default|code|custom|execute|pair_programming.
  - Consequence: in Default/exec mode a skill must ask in plain assistant text instead.

## 7. Feature flag for spawn_agent

- **No flag is needed in 0.174.**
- rollouts with no `[features]` in config show:
  - `turn_context.multi_agent_version = "v2"`.
  - `world_state` multi-agent mode `explicitRequestOnly`.
  - Collab tools `spawn_agent`, `wait_agent`, `list_agents`, `send_message`, `followup_task`, `interrupt_agent` all available.
- docs: `agents.enabled` defaults to true.
- `codex features list`: `multi_agent` deprecated (true), `multi_agent_v2` stable (false), `multi_agent_v2_dynamic_tools` under development (false).
- bin: "`[features].multi_agent` is deprecated. It still controls the V1 fallback. `[agents].enabled = false` disables subagent tools … unless `[features].multi_agent_v2` is enabled."
- Explicit syntax if needed:
  ```toml
  [features]
  multi_agent_v2 = true
  ```
  or `codex --enable multi_agent_v2 …`, or `codex features enable multi_agent_v2` (that last one writes config).
- `explicitRequestOnly` means the model spawns only when the user/skill text explicitly asks for subagents. The poe skill text must say so plainly.

## 8. SKILL.md variables and own dir

- **No variable expansion.** The docs (learn.chatgpt.com/docs/build-skills) describe no placeholder substitution. bin has no `SKILL_DIR`/`{baseDir}`/plugin-root var. The migrator's `references/differences.md` says Claude `$ARGUMENTS` and similar are not expanded. The `$name` syntax only invokes a skill.
- **Own dir:**
  - The model gets each skill's path in the initial skills list (docs: "the initial list also includes each skill's file path").
  - rollouts `world_state` host-skills block: short paths plus a "Skill roots" table (`r0` = absolute dir) "that can be expanded into an absolute path".
  - So SKILL.md should say "scripts are in `scripts/` next to this SKILL.md", and the model resolves them from the listed path.
- Skill locations (docs):
  - `.agents/skills` in each dir from cwd up to the repo root.
  - `~/.agents/skills`, `/etc/codex/skills`, the bundled system skills, and plugin `skills` dirs.
- Required frontmatter: `name`, `description`. Optional `agents/openai.yaml` sets UI and invocation policy, e.g. `allow_implicit_invocation`.

## 9. `project_doc_fallback_filenames`

- bin default-config dump: `project_doc_fallback_filenames = []`, a top-level key in `~/.codex/config.toml` next to `project_doc_max_bytes = 32768` and `project_root_markers = [".git"]`.
- Syntax:
  ```toml
  project_doc_fallback_filenames = ["CLAUDE.md"]
  ```
- Semantics (docs, AGENTS.md guide):
  - In each dir, Codex looks for `AGENTS.override.md`, then `AGENTS.md`, then the fallback names in order.
  - It uses the first one found per dir.
  - The total is capped by `project_doc_max_bytes`.

---

## Synthetic rollout examples (invented values; one JSON line each)

Parent `session_meta`:
```json
{"timestamp":"2026-01-01T00:00:00.000Z","type":"session_meta","ordinal":0,"payload":{"id":"11111111-1111-4111-8111-111111111111","session_id":"11111111-1111-4111-8111-111111111111","timestamp":"2026-01-01T00:00:00.000Z","cwd":"/tmp/proj","originator":"codex_exec","cli_version":"0.174.0","source":"exec","thread_source":"user","model_provider":"openai","history_mode":"paginated"}}
```

Child (subagent) `session_meta`:
```json
{"timestamp":"2026-01-01T00:01:00.000Z","type":"session_meta","ordinal":0,"payload":{"id":"22222222-2222-4222-8222-222222222222","session_id":"22222222-2222-4222-8222-222222222222","timestamp":"2026-01-01T00:01:00.000Z","cwd":"/tmp/proj","originator":"codex_exec","cli_version":"0.174.0","source":{"subagent":{"thread_spawn":{"parent_thread_id":"11111111-1111-4111-8111-111111111111","depth":1,"agent_path":"/root/phase_1a","agent_nickname":"Ada","agent_role":"phase-worker"}}},"thread_source":"subagent","model_provider":"openai","history_mode":"paginated"}}
```

`turn_context`:
```json
{"timestamp":"2026-01-01T00:00:01.000Z","type":"turn_context","ordinal":1,"payload":{"turn_id":"turn-1","root_turn_id":"turn-1","cwd":"/tmp/proj","model":"gpt-x","effort":"medium","summary":"auto","approval_policy":"never","sandbox_policy":{"type":"workspace-write"},"multi_agent_version":"v2"}}
```

User message:
```json
{"timestamp":"2026-01-01T00:00:02.000Z","type":"response_item","ordinal":2,"metadata":{},"payload":{"type":"message","role":"user","content":[{"type":"input_text","text":"run phase 1"}]}}
```

Developer message:
```json
{"timestamp":"2026-01-01T00:00:02.100Z","type":"response_item","ordinal":3,"metadata":{},"payload":{"type":"message","role":"developer","content":[{"type":"input_text","text":"synthetic developer note"}]}}
```

Assistant message:
```json
{"timestamp":"2026-01-01T00:00:09.000Z","type":"response_item","ordinal":9,"metadata":{},"payload":{"type":"message","role":"assistant","phase":"final_answer","content":[{"type":"output_text","text":"Phase 1 done."}]}}
```

Reasoning:
```json
{"timestamp":"2026-01-01T00:00:03.000Z","type":"response_item","ordinal":4,"metadata":{},"payload":{"type":"reasoning","summary":[{"type":"summary_text","text":"Plan the phase."}],"encrypted_content":"AAAA"}}
```

`function_call` (shell):
```json
{"timestamp":"2026-01-01T00:00:04.000Z","type":"response_item","ordinal":5,"metadata":{},"payload":{"type":"function_call","name":"exec_command","arguments":"{\"cmd\":\"ls\"}","call_id":"call_1"}}
```

`function_call_output`:
```json
{"timestamp":"2026-01-01T00:00:04.500Z","type":"response_item","ordinal":6,"metadata":{},"payload":{"type":"function_call_output","call_id":"call_1","output":"README.md\n"}}
```

`spawn_agent` call (v2):
```json
{"timestamp":"2026-01-01T00:00:05.000Z","type":"response_item","ordinal":7,"metadata":{},"payload":{"type":"function_call","namespace":"collaboration","name":"spawn_agent","arguments":"{\"task_name\":\"phase_1a\",\"agent_type\":\"phase-worker\",\"fork_turns\":\"none\",\"message\":\"Do unit 1A.\"}","call_id":"call_2"}}
```

`spawn_agent` output:
```json
{"timestamp":"2026-01-01T00:00:05.500Z","type":"response_item","ordinal":8,"metadata":{},"payload":{"type":"function_call_output","call_id":"call_2","output":"{\"agent_id\":\"22222222-2222-4222-8222-222222222222\",\"nickname\":\"Ada\"}"}}
```

`custom_tool_call`:
```json
{"timestamp":"2026-01-01T00:00:06.000Z","type":"response_item","ordinal":10,"metadata":{},"payload":{"type":"custom_tool_call","name":"exec","input":"await tools.exec_command({cmd:'ls'})","call_id":"call_3","status":"completed"}}
```

`custom_tool_call_output`:
```json
{"timestamp":"2026-01-01T00:00:06.500Z","type":"response_item","ordinal":11,"metadata":{},"payload":{"type":"custom_tool_call_output","call_id":"call_3","output":[{"type":"input_text","text":"README.md"}]}}
```

`task_started`:
```json
{"timestamp":"2026-01-01T00:00:01.500Z","type":"event_msg","ordinal":12,"payload":{"type":"task_started","turn_id":"turn-1","collaboration_mode_kind":"default","model_context_window":200000}}
```

`token_count`:
```json
{"timestamp":"2026-01-01T00:00:08.000Z","type":"event_msg","ordinal":13,"payload":{"type":"token_count","info":{"total_token_usage":{"input_tokens":1200,"cached_input_tokens":800,"cache_write_input_tokens":0,"output_tokens":150,"reasoning_output_tokens":50,"total_tokens":1350},"last_token_usage":{"input_tokens":600,"cached_input_tokens":400,"cache_write_input_tokens":0,"output_tokens":75,"reasoning_output_tokens":25,"total_tokens":675},"model_context_window":200000},"rate_limits":null}}
```

`task_complete`:
```json
{"timestamp":"2026-01-01T00:00:10.000Z","type":"event_msg","ordinal":14,"payload":{"type":"task_complete","turn_id":"turn-1","last_agent_message":"Phase 1 done.","duration_ms":9000}}
```

`token_usage_record`:
```json
{"timestamp":"2026-01-01T00:00:08.100Z","type":"token_usage_record","ordinal":15,"payload":{"model":"gpt-x","response_id":"resp_1","session_id":"11111111-1111-4111-8111-111111111111","thread_id":"11111111-1111-4111-8111-111111111111","turn_id":"turn-1","root_turn_id":"turn-1","usage":{"input_tokens":600,"cached_input_tokens":400,"output_tokens":75,"reasoning_output_tokens":25,"total_tokens":675},"turn_token_usage":{"total_tokens":675},"thread_token_usage":{"total_tokens":1350}}}
```

Notes on examples:
- The `spawn_agent` output shape, `thread_source:"subagent"`, and `namespace:"collaboration"` are inferred and *static*.
- Fixtures should not depend on them beyond the `call_id` linkage.
