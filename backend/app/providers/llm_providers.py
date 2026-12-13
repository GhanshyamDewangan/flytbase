import asyncio
import json
from typing import Any

import httpx

from app.core.config import Settings, get_settings
from app.core.logging import get_logger
from app.providers.base import PerceptionProvider
from app.providers.simulated_perception import SimulatedTextPerceptionProvider
from app.schemas.perception import PerceptionResult
from app.schemas.simulation import FrameInput

logger = get_logger(__name__)

_SYSTEM_PROMPT = (
    "You are a security perception parser. Extract ONLY objects, colors, brands, models, and "
    "activities explicitly stated in the frame description. Never invent brands, models, or facts. "
    "Return strict JSON matching: "
    '{"objects":[{"object_type":"vehicle|person|equipment|animal|unknown","category":"...","color":null,'
    '"brand":null,"model":null,"confidence":0.9}],"activities":[{"activity_type":"...",'
    '"description":"...","confidence":0.9}],"location_context":null,"confidence":0.9}.'
)


class LLMPerceptionProvider(PerceptionProvider):
    """
    Provider-independent LLM perception client supporting OpenAI, Anthropic, and Groq.
    Automatically retries transient failures and falls back to SimulatedTextPerceptionProvider
    if credentials are missing or the external provider fails.
    """

    prompt_version = "v1.0"

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.provider_name = f"LLMPerceptionProvider:{self.settings.ai_provider}"
        self.model_name = self.settings.ai_model
        self._fallback = SimulatedTextPerceptionProvider()

    def _has_credentials(self) -> bool:
        p = self.settings.ai_provider
        if p == "openai":
            return bool(self.settings.openai_api_key)
        if p == "anthropic":
            return bool(self.settings.anthropic_api_key)
        if p == "groq":
            return bool(self.settings.groq_api_key)
        return False

    async def analyze_frame(self, frame: FrameInput) -> PerceptionResult:
        if self.settings.ai_provider == "deterministic" or not self._has_credentials():
            result = await self._fallback.analyze_frame(frame)
            if self.settings.ai_provider != "deterministic":
                result.used_fallback = True
                result.uncertainty_notes.append(
                    f"Fallback used: credentials missing for provider '{self.settings.ai_provider}'."
                )
            return result

        last_err: Exception | None = None
        for attempt in range(self.settings.ai_max_retries + 1):
            try:
                raw_json = await self._call_provider(frame.description)
                parsed = PerceptionResult.model_validate(
                    {
                        **raw_json,
                        "frame_id": frame.frame_id,
                        "source_type": "vision_model" if frame.source_type == "vision_model" else "llm_text",
                        "provider": self.provider_name,
                        "model_name": self.model_name,
                        "prompt_version": self.prompt_version,
                        "used_fallback": False,
                    }
                )
                return parsed
            except Exception as exc:
                last_err = exc
                logger.warning(
                    "LLM perception attempt %d failed (%s): %s",
                    attempt + 1,
                    self.settings.ai_provider,
                    exc,
                )
                if attempt < self.settings.ai_max_retries:
                    await asyncio.sleep(0.5 * (2**attempt))

        logger.error("All LLM perception attempts failed; using deterministic fallback: %s", last_err)
        fallback_result = await self._fallback.analyze_frame(frame)
        fallback_result.used_fallback = True
        fallback_result.uncertainty_notes.append(
            f"Fallback used after provider error: {type(last_err).__name__}"
        )
        return fallback_result

    async def _call_provider(self, description: str) -> dict[str, Any]:
        timeout = httpx.Timeout(self.settings.ai_timeout_seconds)
        provider = self.settings.ai_provider
        user_content = f"Frame description: {description}"

        async with httpx.AsyncClient(timeout=timeout) as client:
            if provider in ("openai", "groq"):
                url = (
                    "https://api.openai.com/v1/chat/completions"
                    if provider == "openai"
                    else "https://api.groq.com/openai/v1/chat/completions"
                )
                api_key = (
                    self.settings.openai_api_key
                    if provider == "openai"
                    else self.settings.groq_api_key
                )
                resp = await client.post(
                    url,
                    headers={"Authorization": f"Bearer {api_key}"},
                    json={
                        "model": self.model_name,
                        "temperature": 0.0,
                        "response_format": {"type": "json_object"},
                        "messages": [
                            {"role": "system", "content": _SYSTEM_PROMPT},
                            {"role": "user", "content": user_content},
                        ],
                    },
                )
                resp.raise_for_status()
                content = resp.json()["choices"][0]["message"]["content"]
                return json.loads(content)

            if provider == "anthropic":
                resp = await client.post(
                    "https://api.anthropic.com/v1/messages",
                    headers={
                        "x-api-key": self.settings.anthropic_api_key,
                        "anthropic-version": "2023-06-01",
                    },
                    json={
                        "model": self.model_name,
                        "max_tokens": 512,
                        "temperature": 0.0,
                        "system": _SYSTEM_PROMPT,
                        "messages": [{"role": "user", "content": user_content}],
                    },
                )
                resp.raise_for_status()
                content = resp.json()["content"][0]["text"]
                return json.loads(content)

        raise ValueError(f"Unsupported AI provider: {provider}")
