from __future__ import annotations

import logging
from typing import Any, Callable

logger = logging.getLogger(__name__)


class Orchestrator:
    """Runs agents in sequence, collecting results into shared state."""

    def __init__(self, state: dict[str, Any]) -> None:
        self.state = state
        self.logs: list[str] = []

    def step(
        self,
        agent_func: Callable[[dict[str, Any]], dict[str, Any]],
        node_name: str,
    ) -> dict[str, Any]:
        """Execute a single agent and merge its output into state.

        Returns:
            The partial dict returned by the agent.
        """
        msg = f"[Node: {node_name}] Starting…"
        logger.info(msg)
        self.logs.append(msg)

        result = agent_func(self.state)
        self.state.update(result)

        done_msg = f"[Node: {node_name}] Done."
        logger.info(done_msg)
        self.logs.append(done_msg)
        return result

    def run_pipeline(
        self,
        steps: list[tuple[Callable[[dict[str, Any]], dict[str, Any]], str]],
    ) -> dict[str, Any]:
        """Run a full list of (agent_func, node_name) steps sequentially."""
        for agent_func, node_name in steps:
            self.step(agent_func, node_name)
        return self.state