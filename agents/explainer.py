"""
Explainer Agent
===============
Produces a human-readable explanation of **why** the fix works, what
assumptions were made, and any caveats.

Outputs added to context
------------------------
- explanation: human-readable explanation
"""

from __future__ import annotations

from typing import Any, Dict

from .base_agent import BaseAgent

SYSTEM_PROMPT = """\
You are an Explainer Agent in a multi-agent debugging system.
You receive the original code, fixed code, issues, root cause, and tests.

Your job:
1. Explain WHY the fix works in clear, jargon-light language.
2. State any assumptions you or the system made.
3. Note caveats or remaining risks.

Return **strictly valid JSON**:
{
  "explanation": "<multi-paragraph explanation>",
  "assumptions": ["<list of assumptions>"],
  "caveats": ["<list of caveats or remaining risks>"],
  "_decisions": ["<reasoning decisions>"]
}
"""


class ExplainerAgent(BaseAgent):
    name = "Explainer"
    role = "Explains why the fix works and what assumptions were made"

    def run(self, context: Dict[str, Any]) -> Dict[str, Any]:
        code = context.get("code", "") or ""
        fixed_code = context.get("fixed_code", "")
        issues = context.get("issues", [])
        root_cause = context.get("root_cause", "")
        tests = context.get("tests", "")

        user_parts = []
        if code:
            user_parts.append(f"### Original Code\n```\n{code}\n```")
        user_parts.append(f"### Fixed Code\n```\n{fixed_code}\n```")
        user_parts.append(f"### Issues\n{issues}")
        user_parts.append(f"### Root Cause\n{root_cause}")
        user_parts.append(f"### Tests\n```\n{tests}\n```")

        raw = self._call_llm(SYSTEM_PROMPT, "\n\n".join(user_parts), json_mode=True)
        result = self._parse_json_response(raw)
        return result
