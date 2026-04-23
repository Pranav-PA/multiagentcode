"""
Base agent class that every specialised agent inherits from.

Each agent:
  * has a ``name`` and ``role`` description
  * receives an LLMClient to call the language model
  * produces structured output via ``run()``
  * keeps an execution log for transparency
"""

from __future__ import annotations

import json
import logging
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from core.llm_client import LLMClient

logger = logging.getLogger(__name__)


@dataclass
class AgentLog:
    """Immutable record of a single agent execution."""
    agent_name: str
    started_at: float
    finished_at: float
    input_summary: str
    output_summary: str
    decisions: List[str] = field(default_factory=list)
    error: Optional[str] = None

    @property
    def duration_ms(self) -> float:
        return (self.finished_at - self.started_at) * 1000


class BaseAgent(ABC):
    """Abstract base class for all agents in the pipeline."""

    name: str = "BaseAgent"
    role: str = "Unspecified"

    def __init__(self, llm: LLMClient) -> None:
        self.llm = llm
        self.logs: List[AgentLog] = []

    # ------------------------------------------------------------------
    # Public interface
    # ------------------------------------------------------------------

    def execute(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """
        Wrapper around ``run`` that handles timing, logging and errors.
        """
        start = time.time()
        input_summary = self._summarize_input(context)
        try:
            result = self.run(context)
            end = time.time()
            log = AgentLog(
                agent_name=self.name,
                started_at=start,
                finished_at=end,
                input_summary=input_summary,
                output_summary=self._summarize_output(result),
                decisions=result.get("_decisions", []),
            )
            self.logs.append(log)
            logger.info(
                "%s finished in %.0f ms", self.name, log.duration_ms
            )
            return result
        except Exception as exc:
            end = time.time()
            log = AgentLog(
                agent_name=self.name,
                started_at=start,
                finished_at=end,
                input_summary=input_summary,
                output_summary="",
                error=str(exc),
            )
            self.logs.append(log)
            logger.exception("%s failed", self.name)
            raise

    @abstractmethod
    def run(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute the agent's core logic.

        *context* carries all data accumulated by earlier agents.
        Returns a dict of new/updated fields to merge into context.
        """
        ...

    # ------------------------------------------------------------------
    # Helpers for subclasses
    # ------------------------------------------------------------------

    def _call_llm(
        self,
        system_prompt: str,
        user_prompt: str,
        json_mode: bool = False,
    ) -> str:
        """Convenience: single-turn LLM call."""
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]
        return self.llm.chat(messages, json_mode=json_mode)

    def _parse_json_response(self, text: str) -> Dict[str, Any]:
        """Best-effort JSON extraction from LLM output."""
        text = text.strip()
        # Try direct parse first
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass
        # Try to find JSON block in markdown
        if "```json" in text:
            start = text.index("```json") + 7
            end = text.index("```", start)
            return json.loads(text[start:end].strip())
        if "```" in text:
            start = text.index("```") + 3
            end = text.index("```", start)
            return json.loads(text[start:end].strip())
        # Try to find first { ... }
        first_brace = text.find("{")
        last_brace = text.rfind("}")
        if first_brace != -1 and last_brace != -1:
            return json.loads(text[first_brace : last_brace + 1])
        raise ValueError(f"Could not parse JSON from LLM response:\n{text[:500]}")

    # ------------------------------------------------------------------
    # Logging helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _summarize_input(context: Dict[str, Any]) -> str:
        keys = list(context.keys())
        code_len = len(context.get("code", "") or "")
        return f"keys={keys}, code_chars={code_len}"

    @staticmethod
    def _summarize_output(result: Dict[str, Any]) -> str:
        safe = {k: v for k, v in result.items() if not k.startswith("_")}
        summary = json.dumps(safe, default=str)
        if len(summary) > 500:
            summary = summary[:500] + "…"
        return summary
