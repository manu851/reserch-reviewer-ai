import logging
import json
import time
from dataclasses import dataclass
from typing import Any

import httpx

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)


class AIProviderError(RuntimeError):
    def __init__(self, provider: str, message: str, *, retryable: bool = False) -> None:
        super().__init__(message)
        self.provider = provider
        self.retryable = retryable


@dataclass(frozen=True)
class ProviderResponse:
    provider: str
    model: str
    text: str
    input_tokens: int
    output_tokens: int

    def estimated_cost_usd(self, settings: Settings | None = None) -> float:
        configured = settings or get_settings()
        prices = {
            "openai": (configured.openai_input_cost_per_million, configured.openai_output_cost_per_million),
            "gemini": (configured.gemini_input_cost_per_million, configured.gemini_output_cost_per_million),
            "groq": (configured.groq_input_cost_per_million, configured.groq_output_cost_per_million),
        }
        input_price, output_price = prices[self.provider]
        return (self.input_tokens * input_price + self.output_tokens * output_price) / 1_000_000


def available_providers(settings: Settings | None = None) -> list[str]:
    configured = settings or get_settings()
    return [
        provider
        for provider, secret in (
            ("openai", configured.openai_api_key),
            ("gemini", configured.google_api_key),
            ("groq", configured.groq_api_key),
        )
        if secret is not None and secret.get_secret_value().strip()
    ]


def provider_order(
    preferred: str,
    *,
    exclude: set[str] | None = None,
    settings: Settings | None = None,
) -> list[str]:
    disabled = exclude or set()
    configured = available_providers(settings)
    order = [preferred, "openai", "gemini", "groq"]
    return [name for name in dict.fromkeys(order) if name in configured and name not in disabled]


def _model_name(provider: str, settings: Settings) -> str:
    return {
        "openai": settings.openai_model,
        "gemini": settings.gemini_model,
        "groq": settings.groq_model,
    }[provider]


def _api_key(provider: str, settings: Settings) -> str:
    secret = {
        "openai": settings.openai_api_key,
        "gemini": settings.google_api_key,
        "groq": settings.groq_api_key,
    }[provider]
    if secret is None or not secret.get_secret_value().strip():
        raise AIProviderError(provider, f"The {provider} API key is not configured.")
    return secret.get_secret_value()


def _extract_openai_text(payload: dict[str, Any]) -> str:
    if isinstance(payload.get("output_text"), str):
        return payload["output_text"]
    output: list[str] = []
    for item in payload.get("output", []):
        for content in item.get("content", []):
            if content.get("type") in {"output_text", "text"}:
                output.append(content.get("text", ""))
    return "\n".join(output).strip()


def _request_payload(
    provider: str,
    *,
    model: str,
    system_prompt: str,
    user_prompt: str,
    schema: dict[str, Any],
    api_key: str,
) -> tuple[str, dict[str, str], dict[str, Any]]:
    if provider == "openai":
        return (
            "https://api.openai.com/v1/responses",
            {"Authorization": f"Bearer {api_key}"},
            {
                "model": model,
                "instructions": system_prompt,
                "input": user_prompt,
                "text": {
                    "format": {
                        "type": "json_schema",
                        "name": "researchmate_result",
                        "strict": False,
                        "schema": schema,
                    }
                },
                "max_output_tokens": 4_000,
            },
        )
    if provider == "gemini":
        return (
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            {"x-goog-api-key": api_key},
            {
                "systemInstruction": {"parts": [{"text": system_prompt}]},
                "contents": [
                    {
                        "role": "user",
                        "parts": [
                            {
                                "text": (
                                    f"{user_prompt}\n\nRequired JSON response schema:\n"
                                    f"{json.dumps(schema, ensure_ascii=False)}\n"
                                    "Return exactly one JSON object matching this schema. Do not add markdown fences."
                                )
                            }
                        ],
                    }
                ],
                "generationConfig": {"responseMimeType": "application/json", "maxOutputTokens": 4_000},
            },
        )
    if provider == "groq":
        return (
            "https://api.groq.com/openai/v1/chat/completions",
            {"Authorization": f"Bearer {api_key}"},
            {
                "model": model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                "response_format": {"type": "json_object"},
                "max_completion_tokens": 4_000,
            },
        )
    raise AIProviderError(provider, "Unsupported AI provider.")


def _parse_response(provider: str, payload: dict[str, Any]) -> tuple[str, int, int]:
    if provider == "openai":
        text = _extract_openai_text(payload)
        usage = payload.get("usage", {})
        input_tokens = int(usage.get("input_tokens", 0))
        output_tokens = int(usage.get("output_tokens", 0))
    elif provider == "gemini":
        candidates = payload.get("candidates", [])
        parts = candidates[0].get("content", {}).get("parts", []) if candidates else []
        text = "\n".join(part.get("text", "") for part in parts).strip()
        usage = payload.get("usageMetadata", {})
        input_tokens = int(usage.get("promptTokenCount", 0))
        output_tokens = int(usage.get("candidatesTokenCount", 0))
    else:
        choices = payload.get("choices", [])
        text = choices[0].get("message", {}).get("content", "") if choices else ""
        usage = payload.get("usage", {})
        input_tokens = int(usage.get("prompt_tokens", 0))
        output_tokens = int(usage.get("completion_tokens", 0))
    if not text:
        raise AIProviderError(provider, "The provider returned an empty response.", retryable=True)
    return text, input_tokens, output_tokens


def generate_json(
    provider: str,
    *,
    system_prompt: str,
    user_prompt: str,
    schema: dict[str, Any],
) -> ProviderResponse:
    settings = get_settings()
    model = _model_name(provider, settings)
    api_key = _api_key(provider, settings)
    url, headers, body = _request_payload(
        provider,
        model=model,
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        schema=schema,
        api_key=api_key,
    )

    for attempt in range(3):
        try:
            response = httpx.post(url, headers=headers, json=body, timeout=90.0)
            if response.status_code == 429 or response.status_code >= 500:
                if attempt < 2:
                    time.sleep(0.5 * (2**attempt))
                    continue
                raise AIProviderError(provider, f"{provider} is temporarily unavailable.", retryable=True)
            response.raise_for_status()
            text, input_tokens, output_tokens = _parse_response(provider, response.json())
            return ProviderResponse(provider, model, text, input_tokens, output_tokens)
        except AIProviderError:
            raise
        except httpx.HTTPStatusError as exc:
            code = exc.response.status_code
            logger.warning("Provider %s returned HTTP %s", provider, code)
            raise AIProviderError(
                provider,
                f"{provider} returned HTTP {code}.",
                retryable=code == 429 or code >= 500,
            ) from exc
        except (httpx.TimeoutException, httpx.TransportError) as exc:
            if attempt < 2:
                time.sleep(0.5 * (2**attempt))
                continue
            logger.warning("Provider %s request failed: %s", provider, type(exc).__name__)
            raise AIProviderError(provider, f"Could not reach {provider} after retries.", retryable=True) from exc
        except (ValueError, KeyError, TypeError) as exc:
            logger.warning("Provider %s returned an unreadable payload", provider)
            raise AIProviderError(provider, f"{provider} returned an unreadable response.", retryable=True) from exc
    raise AIProviderError(provider, f"{provider} is unavailable.", retryable=True)
