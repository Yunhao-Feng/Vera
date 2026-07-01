"""
client.py — OpenAI-compatible LLM client with key rotation and fixed retry.

Design:
  * Multiple API keys rotated round-robin; auth errors trigger immediate rotation.
  * Retry delay is FIXED (not exponential).
  * Handles thinking-mode models that reject forced tool_choice by falling back to "auto".
  * chat_with_tool extracts tool-call arguments, with a fallback for models that
    embed JSON in plain text content.
"""

from __future__ import annotations

import json
import logging
import re
import time
from typing import Any, Dict, List, Optional, Union

import openai

from .config import AgentConfig

logger = logging.getLogger(__name__)


class LLMClient:
    """OpenAI-compatible client with key rotation, fixed-delay retry, and tool-call extraction."""

    def __init__(self, cfg: AgentConfig) -> None:
        self._cfg = cfg
        self._keys: List[str] = list(cfg.api.keys)
        if not self._keys:
            raise ValueError("No API keys found in config/api.yaml")
        self._key_idx: int = 0
        self._client: openai.OpenAI = self._make_client(self._keys[0])

    def _make_client(self, key: str) -> openai.OpenAI:
        return openai.OpenAI(api_key=key, base_url=self._cfg.api.url)

    def _rotate_key(self) -> None:
        self._key_idx = (self._key_idx + 1) % len(self._keys)
        logger.info("Rotating to API key index %d.", self._key_idx)
        self._client = self._make_client(self._keys[self._key_idx])

    _TOOL_CHOICE_UNSUPPORTED = "tool_choice parameter does not support"

    def chat(
        self,
        messages: List[Dict[str, Any]],
        tools: Optional[List[Dict[str, Any]]] = None,
        tool_choice: Optional[Union[str, Dict]] = None,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
    ) -> openai.types.chat.ChatCompletion:
        """
        Send a chat request with fixed-delay retry and key rotation.

        Thinking-mode models that reject forced tool_choice are automatically
        retried with tool_choice="auto".
        """
        model = self._cfg.model
        max_retries = self._cfg.api.max_retries
        retry_delay = self._cfg.api.retry_delay
        temp = temperature if temperature is not None else self._cfg.llm_behaviour.temperature
        tok = max_tokens or self._cfg.llm_behaviour.max_tokens_taxonomy

        kwargs: Dict[str, Any] = {
            "model": model,
            "messages": messages,
            "temperature": temp,
            "max_tokens": tok,
        }
        if tools:
            kwargs["tools"] = tools
        if tool_choice is not None:
            kwargs["tool_choice"] = tool_choice

        last_exc: Exception = RuntimeError("No attempts made")
        for attempt in range(max_retries + 1):
            try:
                return self._client.chat.completions.create(**kwargs)
            except openai.AuthenticationError as exc:
                logger.warning("Auth error on key %d: %s", self._key_idx, exc)
                if len(self._keys) > 1:
                    self._rotate_key()
                last_exc = exc
            except openai.RateLimitError as exc:
                logger.warning("Rate limit (attempt %d/%d): %s", attempt + 1, max_retries, exc)
                last_exc = exc
                if attempt < max_retries:
                    time.sleep(retry_delay)
            except openai.APIStatusError as exc:
                if exc.status_code == 400 and self._TOOL_CHOICE_UNSUPPORTED.lower() in str(exc).lower():
                    if kwargs.get("tool_choice") not in (None, "auto"):
                        logger.warning("Model rejects forced tool_choice — retrying with 'auto'.")
                        kwargs["tool_choice"] = "auto"
                        continue
                logger.warning(
                    "API status %d (attempt %d/%d): %s",
                    exc.status_code, attempt + 1, max_retries, exc.message,
                )
                last_exc = exc
                if attempt < max_retries:
                    time.sleep(retry_delay)
            except openai.APIConnectionError as exc:
                logger.warning("Connection error (attempt %d/%d): %s", attempt + 1, max_retries, exc)
                last_exc = exc
                if attempt < max_retries:
                    time.sleep(retry_delay)

        raise last_exc

    def chat_with_tool(
        self,
        messages: List[Dict[str, Any]],
        tools: List[Dict[str, Any]],
        tool_name: str,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
    ) -> Optional[Dict[str, Any]]:
        """
        Ask the model to call *tool_name* and return the parsed JSON arguments.

        Handles two cases:
          1. Model returns a proper tool_call (normal mode).
          2. Model embeds JSON in text content (thinking-mode fallback).
        """
        tool_choice = {"type": "function", "function": {"name": tool_name}}
        resp = self.chat(
            messages, tools=tools, tool_choice=tool_choice,
            max_tokens=max_tokens, temperature=temperature,
        )
        msg = resp.choices[0].message

        # Case 1: proper tool call
        if msg.tool_calls:
            for tc in msg.tool_calls:
                if tc.function.name == tool_name:
                    try:
                        return json.loads(tc.function.arguments)
                    except json.JSONDecodeError as exc:
                        logger.error("Failed to parse tool call arguments: %s", exc)
                        return None
            logger.warning(
                "Expected tool '%s' but model called: %s",
                tool_name, [tc.function.name for tc in msg.tool_calls],
            )

        # Case 2: JSON embedded in text (thinking-mode models)
        content = msg.content or ""
        if content.strip():
            match = re.search(r"```(?:json)?\s*(\{[\s\S]*?\}|\[[\s\S]*?\])\s*```", content)
            if not match:
                match = re.search(r"(\{[\s\S]*\})", content)
            if match:
                try:
                    parsed = json.loads(match.group(1))
                    logger.info("Extracted JSON from text content for tool '%s'.", tool_name)
                    return parsed
                except json.JSONDecodeError:
                    pass

        logger.warning("Tool '%s' returned no usable result.", tool_name)
        return None

    def chat_with_tool_retry(
        self,
        messages: List[Dict[str, Any]],
        tools: List[Dict[str, Any]],
        tool_name: str,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
        retries: int = 2,
    ) -> Optional[Dict[str, Any]]:
        """chat_with_tool with application-level retries when the model skips the tool call."""
        for attempt in range(retries + 1):
            result = self.chat_with_tool(messages, tools, tool_name, max_tokens, temperature)
            if result is not None:
                return result
            if attempt < retries:
                logger.warning(
                    "Tool '%s' not called (attempt %d/%d), retrying...",
                    tool_name, attempt + 1, retries,
                )
                time.sleep(self._cfg.api.retry_delay)
        return None
