"""Gemini API wrapper with basic error handling and optional streaming."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Generator

from google import genai
from google.genai import types

MODEL_NAME = "gemini-3-flash-preview"


class GeminiClientError(Exception):
    """Raised when Gemini API call fails."""


@dataclass
class GeminiResponse:
    text: str
    latency_ms: int
    tokens_in: int | None = None
    tokens_out: int | None = None


class GeminiClient:
    """Small client for generating content with Gemini."""

    def __init__(self, api_key: str):
        self.client = genai.Client(api_key=api_key)

    def ping(self) -> None:
        """Quick validity check for API key."""
        try:
            self.client.models.generate_content(
                model=MODEL_NAME,
                contents="짧게 '연결 성공'이라고만 답해줘.",
                config=types.GenerateContentConfig(max_output_tokens=16),
            )
        except Exception as exc:  # SDK wraps HTTP errors into exceptions.
            raise GeminiClientError(self._friendly_error(exc)) from exc

    def stream_generate(self, system_prompt: str, user_message: str) -> Generator[str, None, GeminiResponse]:
        """Stream model tokens and return a final GeminiResponse."""
        start = time.perf_counter()
        pieces: list[str] = []
        tokens_in: int | None = None
        tokens_out: int | None = None
        try:
            stream = self.client.models.generate_content_stream(
                model=MODEL_NAME,
                contents=[
                    types.Content(role="user", parts=[types.Part(text=f"[SYSTEM]\n{system_prompt}")]),
                    types.Content(role="user", parts=[types.Part(text=user_message)]),
                ],
            )
            for chunk in stream:
                text = getattr(chunk, "text", "") or ""
                if text:
                    pieces.append(text)
                    yield text
                usage = getattr(chunk, "usage_metadata", None)
                if usage:
                    tokens_in = getattr(usage, "prompt_token_count", tokens_in)
                    tokens_out = getattr(usage, "candidates_token_count", tokens_out)
        except Exception as exc:
            raise GeminiClientError(self._friendly_error(exc)) from exc

        latency = int((time.perf_counter() - start) * 1000)
        return GeminiResponse(
            text="".join(pieces).strip(),
            latency_ms=latency,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
        )

    @staticmethod
    def _friendly_error(exc: Exception) -> str:
        message = str(exc)
        if "401" in message or "403" in message:
            return "인증에 실패했어요. API Key를 다시 확인해 주세요."
        if "429" in message:
            return "요청이 많아요(429). 잠시 후 다시 시도해 주세요."
        if any(code in message for code in ["500", "502", "503", "504"]):
            return "Gemini 서버가 잠시 불안정해요. 잠시 후 재시도해 주세요."
        return f"Gemini 호출 중 오류가 발생했어요: {message}"
