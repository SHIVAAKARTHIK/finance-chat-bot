"""The Python engine: our own ReAct loop (REACT_ENGINE=own, the default). Works with every model."""
from finchat_agents.runtime.engine import Engine

from .loop import run_loop

ENGINE = Engine(name="own", applies=lambda extras, agent, llm: True, run=run_loop, contract=1)

__all__ = ["ENGINE", "run_loop"]
