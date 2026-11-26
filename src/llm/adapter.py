"""
LLM Provider Abstraction Adapter for CrimeGraph AI.

Provides a unified interface for language model completion and structured output.
Supports:
1. Google Gemini (via google-genai SDK or direct REST API)
2. Mock / Deterministic test provider (for offline unit tests & CI)
3. Ready for OpenAI / Anthropic / Ollama adapters without changing the core system.
"""

from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request
from abc import ABC, abstractmethod
from typing import Any, Dict, Optional, Type, TypeVar

from pydantic import BaseModel

from src.config import get_settings

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)


class BaseLLMAdapter(ABC):
    """Abstract base class for all LLM providers."""

    @abstractmethod
    def generate_text(
        self,
        prompt: str,
        system_instruction: Optional[str] = None,
        temperature: float = 0.2,
        max_tokens: int = 4096,
    ) -> str:
        """Generate unstructured text completion."""
        pass

    @abstractmethod
    def generate_structured(
        self,
        prompt: str,
        response_model: Type[T],
        system_instruction: Optional[str] = None,
        temperature: float = 0.1,
    ) -> T:
        """Generate a response strictly validated against a Pydantic schema."""
        pass


class GeminiAdapter(BaseLLMAdapter):
    """Google Gemini LLM adapter using direct REST API for maximum reliability."""

    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        settings = get_settings()
        self.api_key = api_key or settings.GOOGLE_API_KEY
        self.model = model or settings.LLM_MODEL
        if not self.api_key:
            raise ValueError("GOOGLE_API_KEY is not set.")

    def generate_text(
        self,
        prompt: str,
        system_instruction: Optional[str] = None,
        temperature: float = 0.2,
        max_tokens: int = 4096,
        response_mime_type: Optional[str] = None,
    ) -> str:
        contents = [{"parts": [{"text": prompt}]}]
        body: Dict[str, Any] = {
            "contents": contents,
            "generationConfig": {
                "temperature": temperature,
                "maxOutputTokens": max_tokens,
            },
        }
        if response_mime_type:
            body["generationConfig"]["responseMimeType"] = response_mime_type

        if system_instruction:
            body["systemInstruction"] = {
                "parts": [{"text": system_instruction}]
            }

        data_bytes = json.dumps(body).encode("utf-8")

        # Candidate models to gracefully fallback if primary model experiences high-demand 503 spikes
        candidate_models = [self.model]
        for fallback in ["gemini-3.5-flash", "gemini-3.1-flash-lite"]:
            if fallback not in candidate_models:
                candidate_models.append(fallback)

        last_error = None
        for current_model in candidate_models:
            url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{current_model}:generateContent?key={self.api_key}"
            )
            max_attempts = 3
            backoff_sec = 2.0

            for attempt in range(1, max_attempts + 1):
                req = urllib.request.Request(
                    url,
                    data=data_bytes,
                    headers={"Content-Type": "application/json"},
                )
                try:
                    with urllib.request.urlopen(req, timeout=45) as resp:
                        data = json.loads(resp.read().decode("utf-8"))
                        candidates = data.get("candidates", [])
                        if not candidates:
                            raise RuntimeError(f"No candidates returned from Gemini API ({current_model})")
                        text = candidates[0].get("content", {}).get("parts", [{}])[0].get("text", "")
                        return text
                except urllib.error.HTTPError as e:
                    err_msg = e.read().decode("utf-8", errors="ignore")
                    last_error = e
                    if e.code in (503, 429) and attempt < max_attempts:
                        logger.warning(
                            "Gemini model %s transient %d on attempt %d/%d. Retrying in %.1fs...",
                            current_model, e.code, attempt, max_attempts, backoff_sec
                        )
                        import time
                        time.sleep(backoff_sec)
                        backoff_sec *= 2.0
                        continue
                    elif e.code in (503, 429):
                        logger.warning(
                            "Gemini model %s 503/429 capacity reached. Trying next candidate fallback model...",
                            current_model
                        )
                        break
                    logger.error("Gemini generateText HTTP Error %d on %s: %s", e.code, current_model, err_msg)
                    raise RuntimeError(f"Gemini API call failed ({e.code}): {err_msg}") from e
                except (urllib.error.URLError, ConnectionResetError, TimeoutError) as net_err:
                    last_error = net_err
                    if attempt < max_attempts:
                        logger.warning(
                            "Gemini network transient '%s' on model %s (attempt %d/%d). Retrying...",
                            net_err, current_model, attempt, max_attempts
                        )
                        import time
                        time.sleep(backoff_sec)
                        backoff_sec *= 2.0
                        continue
                    break

        if last_error:
            raise RuntimeError(f"Gemini API all models exhausted: {last_error}")
        raise RuntimeError("Gemini API call failed with unknown error.")

    def generate_structured(
        self,
        prompt: str,
        response_model: Type[T],
        system_instruction: Optional[str] = None,
        temperature: float = 0.1,
    ) -> T:
        """
        Generate structured output adhering to response_model schema.
        Instructs Gemini to return pure JSON conforming to the Pydantic schema.
        """
        schema_json = json.dumps(response_model.model_json_schema(), indent=2)
        instruction = (
            f"{system_instruction or ''}\n\n"
            f"CRITICAL REQUIREMENT: You MUST respond with ONLY a valid JSON object conforming exactly to this schema:\n"
            f"```json\n{schema_json}\n```\n"
            f"Do not include any introductory remarks, markdown code blocks, or trailing commentary. Just the pure JSON."
        )

        raw_response = self.generate_text(
            prompt=prompt,
            system_instruction=instruction,
            temperature=temperature,
            max_tokens=8192,
            response_mime_type="application/json",
        )

        # Clean markdown code fences if present
        clean_text = raw_response.strip()
        if clean_text.startswith("```json"):
            clean_text = clean_text[7:]
        elif clean_text.startswith("```"):
            clean_text = clean_text[3:]
        if clean_text.endswith("```"):
            clean_text = clean_text[:-3]
        clean_text = clean_text.strip()

        try:
            import json_repair
            parsed = json_repair.loads(clean_text)
            return response_model.model_validate(parsed)
        except Exception:
            try:
                parsed = json.loads(clean_text)
                return response_model.model_validate(parsed)
            except Exception as ex:
                start_idx = clean_text.find("{")
                end_idx = clean_text.rfind("}")
                if start_idx != -1 and end_idx != -1 and end_idx > start_idx:
                    try:
                        import json_repair
                        sub_parsed = json_repair.loads(clean_text[start_idx : end_idx + 1])
                        return response_model.model_validate(sub_parsed)
                    except Exception:
                        pass
                logger.error("Failed to parse structured output into %s: %s\nRaw:\n%s", response_model.__name__, ex, raw_response)
                raise RuntimeError(f"Failed to validate LLM output into {response_model.__name__}: {ex}") from ex


class MockLLMAdapter(BaseLLMAdapter):
    """Deterministic mock adapter for offline testing and verification."""

    def __init__(self, canned_response: Optional[str] = None):
        self.canned_response = canned_response or "Mock analytical response."

    def generate_text(
        self,
        prompt: str,
        system_instruction: Optional[str] = None,
        temperature: float = 0.2,
        max_tokens: int = 4096,
    ) -> str:
        return self.canned_response

    def generate_structured(
        self,
        prompt: str,
        response_model: Type[T],
        system_instruction: Optional[str] = None,
        temperature: float = 0.1,
    ) -> T:
        # Provide valid default fields for Pydantic models with required fields
        model_name = response_model.__name__
        if model_name == "AnalysisResult":
            mock_data = {
                "summary": "Mock investigative analysis summary.",
                "limitations": ["Mock testing environment."],
                "findings": [],
            }
        elif model_name == "ContradictionReport":
            mock_data = {"contradictions": [], "summary": "No contradictions found."}
        elif model_name == "MissingEvidenceReport":
            mock_data = {"missing_items": [], "summary": "No gaps noted."}
        elif model_name == "HypothesisReport":
            mock_data = {"hypotheses": [], "summary": "Test hypotheses generated."}
        else:
            mock_data = {}
        return response_model.model_validate(mock_data)


_default_adapter: Optional[BaseLLMAdapter] = None


def get_llm_adapter() -> BaseLLMAdapter:
    """Return configured LLM adapter singleton."""
    global _default_adapter
    if _default_adapter is None:
        settings = get_settings()
        if settings.LLM_PROVIDER.lower() == "gemini":
            _default_adapter = GeminiAdapter()
        else:
            _default_adapter = MockLLMAdapter()
    return _default_adapter
