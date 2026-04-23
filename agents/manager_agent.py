"""
Manager Agent
=============
Top-level orchestrator that controls the execution order of all sub-agents,
manages the state machine, and aggregates results.

This agent does NOT use an LLM — it is pure logic.
"""

from __future__ import annotations

import logging
import time
from typing import Any, Callable, Dict, List, Optional

from core.llm_client import LLMClient
from state_machine.states import State, StateMachine

from .base_agent import AgentLog
from .context_analyzer import ContextAnalyzerAgent
from .debug_analyzer import DebugAnalyzerAgent
from .explainer import ExplainerAgent
from .fixer import FixerAgent
from .tester import TesterAgent

logger = logging.getLogger(__name__)


class ManagerAgent:
    """
    Orchestrates the multi-agent debugging pipeline and enforces the
    human-in-the-loop workflow via the state machine.
    """

    def __init__(
        self,
        llm: LLMClient,
        on_progress: Optional[Callable[[str, str], None]] = None,
    ) -> None:
        """
        Parameters
        ----------
        llm : LLMClient
            Shared LLM client passed to every sub-agent.
        on_progress : callable, optional
            ``(agent_name, status_message)`` callback fired as agents run.
        """
        self.llm = llm
        self.state_machine = StateMachine()
        self.on_progress = on_progress or (lambda *_: None)

        # Instantiate sub-agents
        self.context_analyzer = ContextAnalyzerAgent(llm)
        self.debug_analyzer = DebugAnalyzerAgent(llm)
        self.fixer = FixerAgent(llm)
        self.tester = TesterAgent(llm)
        self.explainer = ExplainerAgent(llm)

    # ------------------------------------------------------------------
    # Main pipeline
    # ------------------------------------------------------------------

    def run_pipeline(
        self,
        code: Optional[str],
        error_message: Optional[str],
        rejection_feedback: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Execute the full agent pipeline and return aggregated results.

        The state machine transitions:
            IDLE → ANALYZING → WAITING_FOR_APPROVAL

        Returns a context dict suitable for the review UI.
        """
        context: Dict[str, Any] = {
            "code": code or "",
            "error_message": error_message or "",
        }

        if rejection_feedback:
            context["rejection_feedback"] = rejection_feedback

        # Determine the starting state transition
        if self.state_machine.state == State.IDLE:
            self.state_machine.transition_to(State.ANALYZING)
        elif self.state_machine.state in (State.REJECTED,):
            self.state_machine.transition_to(State.RE_ANALYZING)
        elif self.state_machine.state == State.ERROR:
            self.state_machine.transition_to(State.ANALYZING)

        try:
            # 1 — Context Analysis
            self.on_progress("Context Analyzer", "Analyzing input…")
            ctx_result = self.context_analyzer.execute(context)
            context.update(ctx_result)

            # 2 — Debug Analysis
            self.on_progress("Debug Analyzer", "Identifying issues…")
            debug_result = self.debug_analyzer.execute(context)
            context.update(debug_result)

            # 3 — Fixer (skip when there's no code at all and input_type == 'error')
            input_type = context.get("input_type", "code")
            if input_type == "error" and not (code or "").strip():
                self.on_progress("Fixer", "Skipped (error-only input)")
                context["fixed_code"] = ""
                context.setdefault("changes_made", [])
            else:
                self.on_progress("Fixer", "Generating fix…")
                fix_result = self.fixer.execute(context)
                context.update(fix_result)

            # 4 — Tester
            self.on_progress("Tester", "Generating tests…")
            test_result = self.tester.execute(context)
            context.update(test_result)

            # 5 — Explainer
            self.on_progress("Explainer", "Writing explanation…")
            explain_result = self.explainer.execute(context)
            context.update(explain_result)

            # Transition to waiting
            self.state_machine.transition_to(State.WAITING_FOR_APPROVAL)
            self.on_progress("Manager", "Waiting for your approval")

        except Exception as exc:
            logger.exception("Pipeline failed")
            self.state_machine.transition_to(State.ERROR, {"error": str(exc)})
            context["pipeline_error"] = str(exc)

        # Attach agent logs
        context["agent_logs"] = self._collect_logs()
        context["state"] = self.state_machine.state.value
        return context

    # ------------------------------------------------------------------
    # Human-decision handlers
    # ------------------------------------------------------------------

    def approve(self) -> None:
        self.state_machine.transition_to(State.APPROVED)
        self.state_machine.transition_to(State.COMPLETED)

    def reject(self) -> None:
        self.state_machine.transition_to(State.REJECTED)

    def modify(self) -> None:
        self.state_machine.transition_to(State.MODIFIED)
        self.state_machine.transition_to(State.COMPLETED)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _collect_logs(self) -> List[Dict[str, Any]]:
        """Aggregate logs from all sub-agents."""
        all_logs: List[AgentLog] = []
        for agent in (
            self.context_analyzer,
            self.debug_analyzer,
            self.fixer,
            self.tester,
            self.explainer,
        ):
            all_logs.extend(agent.logs)

        return [
            {
                "agent": log.agent_name,
                "duration_ms": round(log.duration_ms, 1),
                "input_summary": log.input_summary,
                "output_summary": log.output_summary,
                "decisions": log.decisions,
                "error": log.error,
            }
            for log in all_logs
        ]

    def reset(self) -> None:
        """Reset the manager for a new session."""
        self.state_machine.reset()
        for agent in (
            self.context_analyzer,
            self.debug_analyzer,
            self.fixer,
            self.tester,
            self.explainer,
        ):
            agent.logs.clear()
