"""Environment-driven provider and web-origin configuration."""

from __future__ import annotations

import os

from app.config import load_environment

load_environment()

DEFAULT_CORS_ORIGINS = (
    "http://localhost:5173",
    "http://127.0.0.1:5173",
)


def inference_provider_name() -> str:
    name = os.getenv("INFERENCE_PROVIDER", "ollama").strip().lower()
    if name not in {"ollama", "openai_compat"}:
        raise ValueError("INFERENCE_PROVIDER must be 'ollama' or 'openai_compat'")
    return name


def cors_origins() -> list[str]:
    configured = os.getenv("CORS_ORIGINS")
    values = configured.split(",") if configured is not None else DEFAULT_CORS_ORIGINS
    origins = [origin.strip().rstrip("/") for origin in values if origin.strip()]
    return origins or list(DEFAULT_CORS_ORIGINS)


def configured_model_id() -> str:
    if inference_provider_name() == "openai_compat":
        return os.getenv("CLOUD_MODEL", "gpt-4o-mini").strip()
    return os.getenv("OLLAMA_MODEL", "noveltrans-ft:q4_k_m").strip()


def create_translation_provider():
    """Construct the selected provider from the current environment."""
    from app.services.translation_provider import (
        OllamaTranslationProvider,
        OpenAICompatibleTranslationProvider,
    )

    provider_name = inference_provider_name()
    if provider_name == "ollama":
        return OllamaTranslationProvider()
    return OpenAICompatibleTranslationProvider()
