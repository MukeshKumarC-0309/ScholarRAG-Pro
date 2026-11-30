"""Module 1C: Gemini API Client (Google GenAI Interactions API).

Uses the current `google-genai` SDK (`client.interactions.create`) with Gemini 4
models (`gemini-4-hydrogen`, `gemini-4-argon`, `gemini-4-neon`, `gemini-3.5-flash-lite`),
supporting streaming text output, strict Pydantic structured JSON outputs, and a
clean fallback indicator when no API key is configured.
"""

from __future__ import annotations

import json
import os
import re
from typing import Generator, Type, TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


class GeminiLLMClient:
    """Unified wrapper for Google Gemini API (Interactions API)."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str = "gemini-4-hydrogen",
    ) -> None:
        self.api_key = (api_key or os.getenv("GEMINI_API_KEY", "")).strip()
        self.model = model
        self._client = None

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key and self.api_key != "your_gemini_api_key_here")

    def _get_client(self):
        if not self.is_configured:
            raise RuntimeError(
                "Gemini API key is not configured. Add GEMINI_API_KEY in the sidebar or .env file."
            )
        if self._client is None:
            from google import genai

            self._client = genai.Client(api_key=self.api_key)
        return self._client

    def generate_text(
        self,
        prompt: str,
        system_instruction: str | None = None,
        max_output_tokens: int = 2048,
    ) -> str:
        """Generate a complete text response using Gemini Interactions API."""
        client = self._get_client()
        kwargs: dict = {
            "model": self.model,
            "input": prompt,
            "generation_config": {"max_output_tokens": max_output_tokens},
        }
        if system_instruction:
            kwargs["system_instruction"] = system_instruction

        interaction = client.interactions.create(**kwargs)
        return (interaction.output_text or "").strip()

    def stream_text(
        self,
        prompt: str,
        system_instruction: str | None = None,
        max_output_tokens: int = 2048,
    ) -> Generator[str, None, None]:
        """Stream text tokens incrementally using Gemini Interactions API."""
        client = self._get_client()
        kwargs: dict = {
            "model": self.model,
            "input": prompt,
            "stream": True,
            "generation_config": {"max_output_tokens": max_output_tokens},
        }
        if system_instruction:
            kwargs["system_instruction"] = system_instruction

        stream = client.interactions.create(**kwargs)
        for event in stream:
            if getattr(event, "event_type", None) == "step.delta":
                delta = getattr(event, "delta", None)
                if delta is not None and getattr(delta, "type", None) == "text":
                    chunk_text = getattr(delta, "text", "")
                    if chunk_text:
                        yield chunk_text

    def generate_structured(
        self,
        prompt: str,
        response_model: Type[T],
        system_instruction: str | None = None,
        max_output_tokens: int = 4096,
    ) -> T:
        """Generate a strictly typed Pydantic object via Gemini structured output."""
        client = self._get_client()
        schema = response_model.model_json_schema()

        kwargs: dict = {
            "model": self.model,
            "input": prompt,
            "generation_config": {"max_output_tokens": max_output_tokens},
            "response_format": {
                "type": "text",
                "mime_type": "application/json",
                "schema": schema,
            },
        }
        if system_instruction:
            kwargs["system_instruction"] = system_instruction

        interaction = client.interactions.create(**kwargs)
        raw_text = (interaction.output_text or "").strip()
        cleaned = self._extract_json(raw_text)
        return response_model.model_validate_json(cleaned)

    @staticmethod
    def _extract_json(raw_text: str) -> str:
        """Strip optional markdown code fences around JSON responses."""
        text = raw_text.strip()
        fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", text)
        if fence_match:
            text = fence_match.group(1).strip()
        # Validate JSON cleanly
        json.loads(text)
        return text
