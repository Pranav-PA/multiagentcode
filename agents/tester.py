"""
Tester Agent
============
Generates pytest-style unit tests for the fixed code.

Outputs added to context
------------------------
- tests: pytest-format test code
"""

from __future__ import annotations

from typing import Any, Dict

from .base_agent import BaseAgent

SYSTEM_PROMPT = """\
You are a Test Generator Agent in a multi-agent debugging system.
You receive the fixed code, the original issues, and the root cause.

Your job:
1. Write pytest-style unit tests that verify the fix.
2. Include at least one test for the original bug (regression test).
3. Include edge-case tests where appropriate.
4. Tests should be self-contained and runnable.

Return **strictly valid JSON**:
{
  "tests": "<full pytest test code as a string>",
  "test_descriptions": [
    {
      "name": "<test function name>",
      "purpose": "<what it verifies>"
    }
  ],
  "_decisions": ["<reasoning decisions>"]
}
"""


class TesterAgent(BaseAgent):
    name = "Tester"
    role = "Generates pytest unit tests to verify the fix"

    def run(self, context: Dict[str, Any]) -> Dict[str, Any]:
        fixed_code = context.get("fixed_code", "")
        issues = context.get("issues", [])
        root_cause = context.get("root_cause", "")
        code = context.get("code", "") or ""

        user_parts = []
        if code:
            user_parts.append(f"### Original Code\n```\n{code}\n```")
        user_parts.append(f"### Fixed Code\n```\n{fixed_code}\n```")
        user_parts.append(f"### Issues Fixed\n{issues}")
        user_parts.append(f"### Root Cause\n{root_cause}")

        raw = self._call_llm(SYSTEM_PROMPT, "\n\n".join(user_parts), json_mode=True)
        result = self._parse_json_response(raw)
        return result
