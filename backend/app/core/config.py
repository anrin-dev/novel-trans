"""Environment-driven provider and web-origin configuration."""

from __future__ import annotations

import os

from app.config import load_environment

load_environment()

DEFAULT_CORS_ORIGINS = (
    "http://localhost:5173",
    "http://127.0.0.1:5173",
)
OLLAMA_GENRE_MODEL_ENV = {
    "xianxia": "OLLAMA_MODEL_XIANXIA",
    "fantasy_scifi": "OLLAMA_MODEL_FANTASY_SCIFI",
    "modern": "OLLAMA_MODEL_MODERN",
}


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


def configured_ollama_model_id(genre: str = "general") -> str:
    fallback = os.getenv("OLLAMA_MODEL", "noveltrans-ft:q4_k_m").strip()
    model_env = OLLAMA_GENRE_MODEL_ENV.get(genre)
    genre_model = os.getenv(model_env, "").strip() if model_env else ""
    return genre_model or fallback


def configured_model_id(genre: str = "general") -> str:
    if inference_provider_name() == "openai_compat":
        return os.getenv("CLOUD_MODEL", "gpt-4o-mini").strip()
    return configured_ollama_model_id(genre)


def create_translation_provider(genre: str = "general"):
    """Construct the selected provider from the current environment."""
    from app.services.translation_provider import (
        OllamaConfig,
        OllamaTranslationProvider,
        OpenAICompatibleTranslationProvider,
    )

    provider_name = inference_provider_name()
    if provider_name == "ollama":
        return OllamaTranslationProvider(
            OllamaConfig.from_environment(genre)
        )
    return OpenAICompatibleTranslationProvider()
