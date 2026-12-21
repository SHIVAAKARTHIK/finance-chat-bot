"""The Anthropic SDK engine (REACT_ENGINE=anthropic_sdk). Claude models only; the Python engine runs the others."""
from finchat_agents.runtime.engine import Engine

from .loop import run_loop_sdk, sdk_engine_available

ENGINE = Engine(name="anthropic_sdk", applies=lambda extras, agent, llm: sdk_engine_available(llm), run=run_loop_sdk,
                contract=1)

__all__ = ["ENGINE", "run_loop_sdk", "sdk_engine_available"]
