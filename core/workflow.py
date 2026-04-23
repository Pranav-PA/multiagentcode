"""
Debug Workflow
==============
High-level façade that ties the Manager Agent, state machine, auth, and
result serialisation together.  Used by the Streamlit app.
"""

from __future__ import annotations

import json
import logging
from typing import Any, Callable, Dict, Optional

from agents.manager_agent import ManagerAgent
from auth.auth_manager import AuthManager
from core.llm_client import LLMClient

logger = logging.getLogger(__name__)


class DebugWorkflow:
    """
    Encapsulates one debugging session end-to-end.

    Usage (from Streamlit)::

        wf = DebugWorkflow(llm, auth, user_id, on_progress=callback)
        result = wf.analyze(code=code, error_message=error)
        # … user reviews …
        final = wf.approve(result)
    """

    def __init__(
        self,
        llm: LLMClient,
        auth: AuthManager,
        user_id: int,
        on_progress: Optional[Callable[[str, str], None]] = None,
    ) -> None:
        self.llm = llm
        self.auth = auth
        self.user_id = user_id
        self.manager = ManagerAgent(llm, on_progress=on_progress)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def analyze(
        self,
        code: Optional[str] = None,
        error_message: Optional[str] = None,
        rejection_feedback: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Run the full pipeline. Returns the aggregated context dict."""
        result = self.manager.run_pipeline(
            code=code,
            error_message=error_message,
            rejection_feedback=rejection_feedback,
        )
        return result

    def approve(self, result: Dict[str, Any]) -> Dict[str, Any]:
        """Mark the current result as approved and persist it."""
        self.manager.approve()
        output = self._build_output(result, status="approved")
        self._persist(result, output)
        return output

    def reject(self, result: Dict[str, Any]) -> Dict[str, Any]:
        """Mark as rejected (caller should then re-run with feedback)."""
        self.manager.reject()
        return self._build_output(result, status="rejected")

    def modify(self, result: Dict[str, Any], modified_code: str) -> Dict[str, Any]:
        """Accept user-edited code as the final fix."""
        self.manager.modify()
        result["fixed_code"] = modified_code
        output = self._build_output(result, status="modified")
        self._persist(result, output)
        return output

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _build_output(self, result: Dict[str, Any], status: str) -> Dict[str, Any]:
        """Build the strict JSON output envelope."""
        input_type = result.get("input_type", "code")
        return {
            "status": status,
            "input_type": input_type,
            "issues": result.get("issues", []),
            "root_cause": result.get("root_cause", ""),
            "fixed_code": result.get("fixed_code", ""),
            "tests": result.get("tests", ""),
            "explanation": result.get("explanation", ""),
            "confidence": result.get("confidence", 0.0),
        }

    def _persist(self, result: Dict[str, Any], output: Dict[str, Any]) -> None:
        """Save to the sessions table."""
        try:
            self.auth.save_session(
                user_id=self.user_id,
                input_type=output["input_type"],
                original_code=result.get("code"),
                error_message=result.get("error_message"),
                status=output["status"],
                result_json=json.dumps(output, indent=2, default=str),
            )
        except Exception:
            logger.exception("Failed to persist session")

    def reset(self) -> None:
        """Reset for a new debugging session."""
        self.manager.reset()
