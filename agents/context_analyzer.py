"""
Context Analyzer Agent
======================
Examines the user's submission (code and/or error message) and produces a
structured summary that the downstream agents rely on.

Outputs added to context
------------------------
- language: detected programming language
- code_summary: what the code does
- error_analysis: structured breakdown of the error (if provided)
- input_type: "code" | "error" | "both"
"""

from __future__ import annotations

from typing import Any, Dict

from .base_agent import BaseAgent

SYSTEM_PROMPT = """\
You are a Context Analyzer for a debugging system.
Your job: examine the submitted code and/or error message and produce a
structured JSON analysis.

Return **strictly valid JSON** with these keys:
{
  "language": "<detected language, e.g. python>",
  "code_summary": "<1-3 sentence description of what the code does>",
  "error_analysis": {
    "error_type": "<e.g. TypeError, SyntaxError, LogicError>",
    "error_location": "<line or area if identifiable>",
    "error_description": "<short description>"
  },
  "imports_used": ["<list of imports/modules>"],
  "complexity": "<simple | moderate | complex>",
  "input_type": "<code | error | both>",
  "_decisions": ["<list of reasoning decisions you made>"]
}

If only an error message is provided (no code), set code_summary to
"No code provided" and infer what you can from the error alone.
"""


class ContextAnalyzerAgent(BaseAgent):
    name = "Context Analyzer"
    role = "Examines user input and produces a structured context summary"

    def run(self, context: Dict[str, Any]) -> Dict[str, Any]:
        code = context.get("code", "") or ""
        error = context.get("error_message", "") or ""

        user_prompt_parts = []
        if code:
            user_prompt_parts.append(f"### Code\n```\n{code}\n```")
        if error:
            user_prompt_parts.append(f"### Error Message\n{error}")

        user_prompt = "\n\n".join(user_prompt_parts) if user_prompt_parts else "No input provided."

        raw = self._call_llm(SYSTEM_PROMPT, user_prompt, json_mode=True)
        result = self._parse_json_response(raw)
        return result
