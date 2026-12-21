# Engines as separate packages (company laptop)

Agree this with Dhivya first: it moves the Claude Agent SDK engine file and changes `runtime/agent.py`.
The company versions of these files are different, so move the code that is there. Do not paste ours over it.

## Result

| Folder in `backend/` | REACT_ENGINE | Later repo |
|---|---|---|
| `finchat_agents/runtime/engine.py` | shared contract, finds the engine | finchat-core |
| `finchat_engine_python/` | `own` (always needed) | finchat-engine-python |
| `finchat_engine_anthropic/` | `anthropic_sdk` | finchat-engine-anthropic |
| `finchat_engine_claude_agent/` | `claude_agent_sdk` | finchat-engine-claude-agent |

Can be copied whole if they do not exist there yet: `tests/test_engines.py`, and each engine folder's `__init__.py`,
`pyproject.toml` and `tests/conftest.py`.

## Copilot prompts, one at a time. Run the tests after each.

**1. Shared contract**

> In backend/finchat_agents/runtime, create engine.py and move into it from loop.py, unchanged: StopReason, the reason
> texts, ToolCallRecord, LoopResult, serialize_output with its helpers, the fallback partial answer function, execute_tool
> and trim_if_large. Rename `_REASON_TEXT` to `REASON_TEXT` and `_fallback_partial` to `fallback_partial`. Leave run_loop in
> loop.py and import what it needs from engine.py. Update every import. Change no behaviour. Show the diff.

**2. One package per engine**

> Move runtime/loop.py to backend/finchat_engine_python/loop.py, runtime/sdk_loop.py to
> backend/finchat_engine_anthropic/loop.py and runtime/claude_agent_sdk_loop.py to
> backend/finchat_engine_claude_agent/loop.py. Change their relative imports to `finchat_agents...`. Engines must not import
> each other: where the Claude engine calls run_loop, use `default_engine().run(...)` from finchat_agents.runtime.engine.
> Move each engine's own tests into its tests folder. Keep every extra feature that is in the Claude engine now.

**3. Finding the engine**

> Add Engine, CONTRACT, load_engine, default_engine and select_engine to runtime/engine.py, and ENGINE_MODULES and
> engine_module to config.py, as in the files I attach. In runtime/agent.py use select_engine instead of importing the three
> engines. The trace field "engine" must keep the values own, anthropic_sdk and claude_agent_sdk.

Attach `runtime/engine.py` and `config.py` from this repo for prompt 3.

## Deployment

The engine folders must be deployed next to `finchat_agents` (see the COPY lines in `deploy/Dockerfile.v3`). Without
`finchat_engine_python` no question can be answered.
