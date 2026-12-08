# 1A: Codex facts — progress
Status: done
## Done
- Read brief, plan, glossary, ADR 0002.
## Next
- Inspect codex --help, ~/.codex layout (read-only), binary strings / docs.
## Findings so far (step 2: rollouts inspected, structure only via scratchpad/schema.py)
- 14 local rollouts; 4 from 0.174.0 (2026-12-07), all top-level (thread_source=user), no subagent rollouts on disk.
- 0.174 session_meta: id==session_id, keys incl account fields (must strip), cli_version, cwd, source, thread_source, originator, history_mode.
- 0.174 records: session_meta, turn_context(model, multi_agent_version=v2), world_state, response_item{message(role developer/user/assistant, phase commentary/final_answer), reasoning(summary[] summary_text, encrypted_content), custom_tool_call(name exec = JS code-mode), custom_tool_call_output, additional_tools, configuration_update}, event_msg{task_started, task_complete, turn_aborted, token_count, item_completed, thread_settings_applied}, token_usage_record(model + usage).
- spawn_agent (collaboration namespace, v2) params: task_name, message, fork_turns(all|none, default all), model, reasoning_effort. NO agent_type in v2 schema seen! Check binary for agent_type/custom agents.
- request_user_input listed in default mode; description says "only available in Plan mode".
## Step 3: binary strings (scratchpad/codex.strings from ~/.codex/packages/standalone/releases/0.174.0-*/bin/codex) + state_5.sqlite schema (read-only)
- Agent role TOML: errors require non-empty `name`, `developer_instructions`; optional `description`, `nickname_candidates`; config.toml `[agents.<name>]` with description/config_file/nickname_candidates/skills. Discovery file agent-roles/src/discovery.rs.
- V1 SpawnAgentArgs(7) has agent_type, fork_context; V2 SpawnAgentArgs(8) has task_name, fork_turns (+ maybe agent_type). Error str: "fork_context is not supported in MultiAgentV2; use fork_turns instead"; "Full-history forked agents inherit the parent agent type; omit agent_type, or spawn without a full-history fork."
- Deprecation str: "[features].multi_agent is deprecated. It still controls the V1 fallback. [agents].enabled=false disables subagent tools ... unless [features].multi_agent_v2 is enabled."
- Env CODEX_THREAD_ID exported to shell commands; == session_meta.id == session_id in 0.174 rollouts (verified thread_id fields == id).
- session_index.jsonl keys: id, thread_name, updated_at (no cwd) -> not reliable for self id.
- Subagent: SessionSource subAgent -> SubAgentSource::ThreadSpawn{parent_thread_id, depth, agent_path, agent_nickname, agent_role}; SessionMeta also forked_from_id. state_5.sqlite thread_spawn_edges(parent_thread_id, child_thread_id, status) + threads.rollout_path. 0 local edges.
## Next: plugin.json/marketplace (codex plugin --help, plugins/cache), skills vars, project_doc_fallback_filenames, web docs.

## Step 4 (F8, F9)
- F8: learn.chatgpt.com/docs/build-skills: no placeholder substitution documented; model sees each skill's path in the initial list. Live world_state host_skills body: short paths + "Skill roots" table (`r0` = abs dir), model expands. Binary strings: no SKILL_DIR/{baseDir} var. -> skill finds own dir from listed path; reference bundled files relative to SKILL.md dir.
- F9: binary default config dump `project_doc_fallback_filenames = []` (top-level, list of strings), sibling `project_doc_max_bytes = 32768`.
- Decided: no `codex exec` run (would write a rollout into ~/.codex/sessions, violates no-writes). CODEX_THREAD_ID + child-rollout location stay "static evidence, not runtime-verified".
- Next: write codex-facts.md, grep check, status done.

## Step 5 (done)
- Wrote poe/poe-multi-harness/codex-facts.md: F1–F9 with sources, *static* markers, 17 synthetic JSON lines (all parse).
- grep -iE "account|email|@": only 2 hits, both CLI syntax (`owner/repo[@ref]`, `<plugin>@<marketplace>`); no user data.
- No codex exec run; no ~/.codex writes. Status: done.
