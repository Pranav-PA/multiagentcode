"""
Fixer Agent
===========
Produces a corrected version of the code based on issues found by the
Debug Analyzer.

Outputs added to context
------------------------
- fixed_code: the corrected source code
"""

from __future__ import annotations

from typing import Any, Dict

from .base_agent import BaseAgent

SYSTEM_PROMPT = """\
You are a Fixer Agent in a multi-agent debugging system.
You receive the original code, identified issues, and the root cause.

Your job:
1. Fix ALL identified issues.
2. Preserve the original code's intent and style.
3. Add brief inline comments (# FIX: ...) next to changed lines.
4. If the original code is missing (error-only input), propose a minimal
   corrected code snippet that addresses the root cause.

Return **strictly valid JSON**:
{
  "fixed_code": "<the fully corrected code as a string>",
  "changes_made": [
    {
      "description": "<what was changed>",
      "reason": "<why>"
    }
  ],
  "_decisions": ["<reasoning decisions>"]
}

IMPORTANT: Return the FULL fixed code, not just a diff.
"""


class FixerAgent(BaseAgent):
    name = "Fixer"
    role = "Generates corrected code that addresses all identified issues"

    def run(self, context: Dict[str, Any]) -> Dict[str, Any]:
        code = context.get("code", "") or ""
        issues = context.get("issues", [])
        root_cause = context.get("root_cause", "")
        error = context.get("error_message", "") or ""

        user_parts = []
        if code:
            user_parts.append(f"### Original Code\n```\n{code}\n```")
        if error:
            user_parts.append(f"### Error Message\n{error}")
        user_parts.append(f"### Issues Found\n{issues}")
        user_parts.append(f"### Root Cause\n{root_cause}")

        feedback = context.get("rejection_feedback")
        if feedback:
            user_parts.append(
                f"### User Feedback from Previous Rejection\n{feedback}\n"
                "Incorporate this feedback into your fix."
            )

        raw = self._call_llm(SYSTEM_PROMPT, "\n\n".join(user_parts), json_mode=True)
        result = self._parse_json_response(raw)
        return result
