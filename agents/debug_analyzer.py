"""
Debug Analyzer Agent
====================
Takes the enriched context from the Context Analyzer and identifies specific
bugs, anti-patterns, and issues in the code.

Outputs added to context
------------------------
- issues: list of detected issues
- root_cause: root-cause explanation
- severity: overall severity rating
- confidence: float 0-1
"""

from __future__ import annotations

from typing import Any, Dict

from .base_agent import BaseAgent

SYSTEM_PROMPT = """\
You are a Debug Analyzer in a multi-agent debugging system.
You receive context about some code and/or an error message from a
Context Analyzer.

Your job:
1. Identify ALL bugs, issues, anti-patterns, and potential problems.
2. Determine the root cause.
3. Rate your confidence (0.0 – 1.0).

Return **strictly valid JSON**:
{
  "issues": [
    {
      "id": 1,
      "title": "<short title>",
      "description": "<detailed description>",
      "location": "<line or area>",
      "severity": "critical | high | medium | low"
    }
  ],
  "root_cause": "<clear root-cause explanation>",
  "severity": "critical | high | medium | low",
  "confidence": 0.85,
  "_decisions": ["<reasoning decisions>"]
}

IMPORTANT:
- If only an error message is provided (no code), do NOT fabricate code.
  Instead infer likely causes from the error text alone and note that no
  code was available for verification.
- Be specific and factual.
"""


class DebugAnalyzerAgent(BaseAgent):
    name = "Debug Analyzer"
    role = "Identifies bugs, issues, and determines root cause"

    def run(self, context: Dict[str, Any]) -> Dict[str, Any]:
        code = context.get("code", "") or ""
        error = context.get("error_message", "") or ""
        ctx_summary = {
            k: context.get(k)
            for k in ("language", "code_summary", "error_analysis", "input_type")
            if context.get(k) is not None
        }

        user_parts = []
        if code:
            user_parts.append(f"### Code\n```\n{code}\n```")
        if error:
            user_parts.append(f"### Error Message\n{error}")
        user_parts.append(f"### Context Analysis\n```json\n{ctx_summary}\n```")

        # Include prior feedback if this is a re-analysis
        feedback = context.get("rejection_feedback")
        if feedback:
            user_parts.append(
                f"### User Feedback from Previous Rejection\n{feedback}\n"
                "Please incorporate this feedback into your analysis."
            )

        raw = self._call_llm(SYSTEM_PROMPT, "\n\n".join(user_parts), json_mode=True)
        result = self._parse_json_response(raw)
        return result
