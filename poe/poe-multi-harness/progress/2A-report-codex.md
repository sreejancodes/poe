# 2A: Report parses Codex rollouts

Status: done

## Plan / decisions
- Detect per file: any record with top-level type in {session_meta, turn_context, response_item, event_msg} -> Codex; else Claude (unchanged path).
- New `CodexTimelineBuilder(TimelineBuilder)` reuses add_step; `Transcript.harness` ("Claude Code" | "Codex CLI").
- Mapping: message user->user, developer->system, assistant->assistant (phase commentary->narration); reasoning summary->thinking; function_call/custom_tool_call->tool_call; *_output->tool_result (paired by call_id); web_search_call->tool_call.
- Tokens: last event_msg token_count info.total_token_usage (cumulative). input = input - cached - cache_write; cache read = cached; cache creation = cache_write; output = output_tokens.
- Model: turn_context.model (+ token_usage_record.model).
- session_meta: only payload.source read (subagent thread_spawn: agent_role, nickname, agent_path); keys matched case-insensitively. Nothing else from it kept.
- event_msg (other than token_count, turn_aborted) and world_state ignored, not counted; unknown top-level types and unknown response_item payload types counted skipped.
- Cost None for Codex; shown "unknown".
- Worker link: first tool_call (any transcript in session) whose result text contains the child thread id (from child session_meta id / file name).
- Fixture: tests/fixtures/poe/codex-task/ (synthetic). Mixed test copies sample-task + codex-task logs into tempdir.


## Progress log
- poe_report.py: CODEX_RECORD_TYPES/CODEX_IGNORED_RECORD_TYPES, CLAUDE_HARNESS/CODEX_HARNESS, Transcript.harness, get_key, codex_output_text, codex_arguments_text, CodexTimelineBuilder, is_codex_rollout, load_transcript picks builder; load_worker (Codex: no meta.json); find_codex_spawn_call; session_cost_text/task_cost_text; session header line `harness: X · model: Y`. Existing tests pass (154; other units added 4).
- Fixture created: tests/fixtures/poe/codex-task/ (plan.md, logs/1111…/1111….jsonl, subagents/agent-2222….jsonl). Smoke check OK: main 11 steps, worker 5, worker linked to spawn_agent, skipped 3, no SYNTHETIC-* strings in HTML.
- Next: add tests to tests/test_poe_report.py.
- Cost: overview card = "unknown" if only Codex sessions; "$x + unknown (Codex sessions)" if mixed; session header "cost: unknown" for Codex.
- Tests added in tests/test_poe_report.py: LoadCodexTaskTest (10), RenderCodexReportTest (3), MixedHarnessTaskTest (3; copies both fixtures' logs/ into a tempdir). Import shutil added.
- Verification: `python3 -m unittest discover -s tests -q` -> Ran 170 tests OK (incl. other units' tests). CLI: `python3 skills/poe/scripts/poe_report.py <scratch copy of codex-task>` and of sample-task -> report.html written, exit 0. Scratch copies in session scratchpad, none in repo fixtures.

## For 2C (Logs section) to match
- Layout: logs/<session-id>/<session-id>.jsonl (orchestrator rollout), logs/<session-id>/subagents/agent-<child thread id>.jsonl. Session dir name = orchestrator thread id.
- Worker file name MUST be agent-<child thread id>.jsonl: report links worker to the parent's tool call whose output text contains that id (spawn_agent output). No .meta.json for Codex.
- Format detected per file by content, so file names need no harness marker.

## Caveats
- Codex tool errors not detected (no documented error flag in function_call_output); errors count stays 0 for Codex.
- cache_write_input_tokens assumed to be included in input_tokens (subtracted), like cached_input_tokens. Example had 0; unverified.
- spawn_agent output shape is inferred (codex-facts); linkage only needs the child id to appear in some tool result.
