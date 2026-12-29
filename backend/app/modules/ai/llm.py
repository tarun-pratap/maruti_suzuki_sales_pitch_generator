"""Model access through LangChain's OpenAI integration with typed structured output.

Two tiers: `capable` (OPENAI_MODEL) for hook selection and composition; `fast` (OPENAI_FAST_MODEL) for need
extraction, objection classification and the semantic support check. Bounded timeouts, one transport retry.
No hidden reasoning is stored. Test doubles live under tests/ only.
"""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field
from typing import Literal, Protocol, TypeVar

from pydantic import BaseModel, ValidationError

from app.config import Settings, get_settings

T = TypeVar("T", bound=BaseModel)
Tier = Literal["capable", "fast"]


class AIUnavailable(Exception):
    """Missing credentials, quota exhaustion, provider outage or timeout."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


class AIInvalidOutput(Exception):
    pass


@dataclass
class CallRecord:
    name: str
    tier: str
    model: str
    ms: int
    input_tokens: int | None = None
    output_tokens: int | None = None


@dataclass
class Usage:
    calls: list[CallRecord] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {"calls": [c.__dict__ for c in self.calls],
                "input_tokens": sum(c.input_tokens or 0 for c in self.calls),
                "output_tokens": sum(c.output_tokens or 0 for c in self.calls)}


class StructuredLLM(Protocol):
    def model_name(self, tier: Tier) -> str: ...

    async def invoke(self, schema: type[T], *, system: str, user: str, tier: Tier, name: str,
                     usage: Usage) -> T: ...


class OpenAIStructuredLLM:
    def __init__(self, settings: Settings | None = None) -> None:
        self.s = settings or get_settings()
        if not self.s.ai_configured:
            raise AIUnavailable("not_configured", "AI pitch is not configured (missing OPENAI_API_KEY or OPENAI_MODEL).")
        from langchain_openai import ChatOpenAI  # imported lazily: the factual app runs without it configured

        key = self.s.openai_api_key.get_secret_value()  # type: ignore[union-attr]
        def effort(v: str | None) -> dict:
            # Only sent when configured: non-reasoning models reject the parameter.
            return {"reasoning_effort": v.strip()} if v and v.strip() else {}

        self._models = {
            "capable": ChatOpenAI(model=self.s.openai_model, api_key=key, timeout=self.s.openai_timeout_s,
                                  max_retries=1, **effort(self.s.openai_reasoning_effort)),
            "fast": ChatOpenAI(model=self.s.openai_fast_model or self.s.openai_model, api_key=key,
                               timeout=min(self.s.openai_timeout_s, 30), max_retries=1,
                               **effort(self.s.openai_fast_reasoning_effort)),
        }

    def model_name(self, tier: Tier) -> str:
        return (self.s.openai_fast_model or self.s.openai_model) if tier == "fast" else self.s.openai_model  # type: ignore

    async def invoke(self, schema: type[T], *, system: str, user: str, tier: Tier, name: str, usage: Usage) -> T:
        import openai

        runnable = self._models[tier].with_structured_output(schema, method="json_schema", strict=True,
                                                             include_raw=True)
        t0 = time.perf_counter()
        try:
            out = await asyncio.wait_for(runnable.ainvoke([("system", system), ("human", user)]),
                                         timeout=self.s.openai_timeout_s + 5)
        except TimeoutError as exc:
            raise AIUnavailable("timeout", "The AI provider did not respond in time.") from exc
        except openai.AuthenticationError as exc:
            raise AIUnavailable("auth", "The AI provider rejected the configured credentials.") from exc
        except openai.RateLimitError as exc:
            raise AIUnavailable("quota", "The AI provider quota or rate limit was reached.") from exc
        except (openai.APIConnectionError, openai.APITimeoutError, openai.InternalServerError) as exc:
            raise AIUnavailable("outage", "The AI provider is unreachable right now.") from exc
        except openai.BadRequestError as exc:
            raise AIUnavailable("bad_request", f"The AI provider refused the request ({exc.code}).") from exc
        except ValidationError as exc:
            raise AIInvalidOutput(str(exc)) from exc
        ms = int((time.perf_counter() - t0) * 1000)
        raw = out.get("raw")
        meta = getattr(raw, "usage_metadata", None) or {}
        usage.calls.append(CallRecord(name=name, tier=tier, model=self.model_name(tier), ms=ms,
                                      input_tokens=meta.get("input_tokens"), output_tokens=meta.get("output_tokens")))
        if out.get("parsing_error") or out.get("parsed") is None:
            raise AIInvalidOutput(str(out.get("parsing_error") or "empty structured output"))
        parsed = out["parsed"]
        return parsed if isinstance(parsed, schema) else schema.model_validate(parsed)


_override: StructuredLLM | None = None


def set_llm_override(llm: StructuredLLM | None) -> None:
    """Tests only: inject a test double."""
    global _override
    _override = llm


def get_llm() -> StructuredLLM:
    if _override is not None:
        return _override
    return OpenAIStructuredLLM()
