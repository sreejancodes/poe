# 0001: Native index mode, not a repowise wrapper

`index` is built inside poe (orchestrator + read-only workers, stdlib only) instead of wrapping repowise. repowise gives a richer code graph and MCP server but is code-only (no notebooks, data, or figures), needs Python 3.11 + Node, is AGPL, and needs an LLM key for prose; poe must index analysis folders and stay dependency-free. Running index as a preset plan through plan/split/execute was rejected as too many approval steps for an init command.
