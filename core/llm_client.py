"""
Configurable LLM client that supports OpenAI and Google Gemini backends.

Set the provider and API key via environment variables or pass them
directly to ``LLMConfig``.

Environment variables
---------------------
LLM_PROVIDER   – "openai" (default) or "gemini"
OPENAI_API_KEY  – required when provider is openai
GEMINI_API_KEY  – required when provider is gemini
LLM_MODEL       – model name override (optional)
"""

from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


@dataclass
class LLMConfig:
    """LLM configuration, populated from env-vars by default."""

    provider: str = field(
        default_factory=lambda: os.getenv("LLM_PROVIDER", "openai").lower()
    )
    api_key: str = field(
        default_factory=lambda: os.getenv("OPENAI_API_KEY", "") or os.getenv("GEMINI_API_KEY", "")
    )
    model: str = field(default="")
    temperature: float = 0.2
    max_tokens: int = 4096

    def __post_init__(self) -> None:
        if not self.model:
            if self.provider == "openai":
                self.model = os.getenv("LLM_MODEL", "gpt-4o")
            else:
                self.model = os.getenv("LLM_MODEL", "gemini-2.0-flash")


class LLMClient:
    """
    Unified interface for calling OpenAI or Gemini LLMs.

    Usage::

        client = LLMClient()        # reads env vars
        response = client.chat([{"role": "user", "content": "Hello"}])
    """

    def __init__(self, config: Optional[LLMConfig] = None) -> None:
        self.config = config or LLMConfig()
        self._validate()

    # ------------------------------------------------------------------
    # Public
    # ------------------------------------------------------------------

    def chat(
        self,
        messages: List[Dict[str, str]],
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        json_mode: bool = False,
    ) -> str:
        """
        Send a chat-completion request and return the assistant text.

        *messages* follows the OpenAI format: list of
        ``{"role": "system"|"user"|"assistant", "content": "..."}``
        """
        temp = temperature if temperature is not None else self.config.temperature
        tokens = max_tokens if max_tokens is not None else self.config.max_tokens

        if self.config.provider == "openai":
            return self._call_openai(messages, temp, tokens, json_mode)
        elif self.config.provider == "gemini":
            return self._call_gemini(messages, temp, tokens, json_mode)
        else:
            raise ValueError(f"Unsupported LLM provider: {self.config.provider}")

    # ------------------------------------------------------------------
    # OpenAI backend
    # ------------------------------------------------------------------

    def _call_openai(
        self,
        messages: List[Dict[str, str]],
        temperature: float,
        max_tokens: int,
        json_mode: bool,
    ) -> str:
        from openai import OpenAI

        client = OpenAI(api_key=self.config.api_key)
        kwargs: Dict[str, Any] = dict(
            model=self.config.model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}

        logger.debug("OpenAI request: model=%s, messages=%d", self.config.model, len(messages))
        response = client.chat.completions.create(**kwargs)
        text = response.choices[0].message.content or ""
        logger.debug("OpenAI response length: %d chars", len(text))
        return text

    # ------------------------------------------------------------------
    # Gemini backend
    # ------------------------------------------------------------------

    def _call_gemini(
        self,
        messages: List[Dict[str, str]],
        temperature: float,
        max_tokens: int,
        json_mode: bool,
    ) -> str:
        import google.generativeai as genai

        genai.configure(api_key=self.config.api_key)

        # Build Gemini-native history
        system_instruction = None
        gemini_history: list[dict] = []
        for msg in messages:
            role = msg["role"]
            content = msg["content"]
            if role == "system":
                system_instruction = content
            elif role == "user":
                gemini_history.append({"role": "user", "parts": [content]})
            elif role == "assistant":
                gemini_history.append({"role": "model", "parts": [content]})

        generation_config = genai.types.GenerationConfig(
            temperature=temperature,
            max_output_tokens=max_tokens,
        )
        if json_mode:
            generation_config.response_mime_type = "application/json"

        model = genai.GenerativeModel(
            model_name=self.config.model,
            system_instruction=system_instruction,
            generation_config=generation_config,
        )

        # The last message should be user; preceding ones form history
        last_message = gemini_history[-1]["parts"][0] if gemini_history else ""
        history_for_chat = gemini_history[:-1] if len(gemini_history) > 1 else []

        chat = model.start_chat(history=history_for_chat)
        logger.debug("Gemini request: model=%s, history=%d", self.config.model, len(history_for_chat))
        response = chat.send_message(last_message)
        text = response.text or ""
        logger.debug("Gemini response length: %d chars", len(text))
        return text

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    def _validate(self) -> None:
        if not self.config.api_key:
            logger.warning(
                "No API key found for provider '%s'. "
                "Set OPENAI_API_KEY or GEMINI_API_KEY environment variable.",
                self.config.provider,
            )
