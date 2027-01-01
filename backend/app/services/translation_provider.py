from __future__ import annotations

import json
import os
import threading
import urllib.error
import urllib.request
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from typing import Protocol, runtime_checkable

from app.config import load_environment
from app.core.config import configured_ollama_model_id

load_environment()

_OLLAMA_TIMEOUT_MESSAGE = (
    "Ollama did not finish before the configured timeout; "
    "the local model may still be processing the chapter."
)


class TranslationProviderError(RuntimeError):
    pass


class LocalModelUnavailable(TranslationProviderError):
    pass


class TranslationProvider(Protocol):
    @property
    def model_id(self) -> str:
        """Return the configured model identifier."""

    def translate(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        temperature: float | None = None,
        format: str | dict | None = None,
    ) -> str:
        """Generate a translation locally."""


@dataclass(frozen=True)
class TranslationMetrics:
    prompt_eval_count: int | None = None
    prompt_eval_duration: int | None = None
    eval_count: int | None = None
    eval_duration: int | None = None
    total_duration: int | None = None

    @property
    def tokens_per_second(self) -> float | None:
        if self.eval_count is None or self.eval_duration is None or self.eval_duration <= 0:
            return None
        return self.eval_count * 1_000_000_000 / self.eval_duration


@dataclass(frozen=True)
class TranslationStreamChunk:
    text: str = ""
    metrics: TranslationMetrics | None = None
    done: bool = False


@runtime_checkable
class StreamingTranslationProvider(Protocol):
    @property
    def model_id(self) -> str: ...

    def stream(
        self,
        system_prompt: str,
        user_prompt: str,
    ) -> Iterator[TranslationStreamChunk]: ...


@dataclass(frozen=True)
class OllamaConfig:
    base_url: str = "http://127.0.0.1:11434"
    model: str = "noveltrans-ft:q4_k_m"
    timeout_seconds: int = 600
    context_tokens: int = 8192
    temperature: float = 0.3

    @classmethod
    def from_environment(cls, genre: str = "general") -> OllamaConfig:
        return cls(
            base_url=os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/"),
            model=configured_ollama_model_id(genre),
            timeout_seconds=int(os.getenv("OLLAMA_TIMEOUT_SECONDS", "600")),
            context_tokens=int(os.getenv("OLLAMA_CONTEXT_TOKENS", "8192")),
            temperature=float(os.getenv("OLLAMA_TEMPERATURE", "0.3")),
        )


class OllamaTranslationProvider:
    def __init__(self, config: OllamaConfig | None = None) -> None:
        self.config = config or OllamaConfig.from_environment()
        if not self.config.model:
            raise ValueError("OLLAMA_MODEL must not be empty")
        if self.config.timeout_seconds <= 0 or self.config.context_tokens <= 0:
            raise ValueError("Ollama timeout and context size must be positive")
        if not 0 <= self.config.temperature <= 2:
            raise ValueError("OLLAMA_TEMPERATURE must be between 0 and 2")

    @property
    def model_id(self) -> str:
        return self.config.model

    def translate(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        temperature: float | None = None,
        format: str | dict | None = None,
        num_predict: int | None = None,
        num_ctx: int | None = None,
    ) -> str:
        request = self._request(
            system_prompt,
            user_prompt,
            stream=False,
            temperature=temperature,
            format=format,
            num_predict=num_predict,
            num_ctx=num_ctx,
        )
        try:
            with urllib.request.urlopen(
                request,
                timeout=self.config.timeout_seconds,
            ) as response:
                body = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            detail = error.read(1000).decode("utf-8", errors="replace")
            if error.code == 404:
                raise TranslationProviderError(
                    f"Ollama could not find model {self.config.model!r}. "
                    "Pull the model with `ollama pull` and retry."
                ) from error
            raise TranslationProviderError(
                f"Ollama returned HTTP {error.code}: {detail}"
            ) from error
        except urllib.error.URLError as error:
            raise LocalModelUnavailable(
                "Cannot connect to Ollama at "
                f"{self.config.base_url}. Start Ollama and verify the local address."
            ) from error
        except TimeoutError as error:
            raise TranslationProviderError(
                "Ollama did not finish before the configured timeout; "
                "the local model may still be processing the chapter."
            ) from error
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise TranslationProviderError("Ollama returned an invalid response") from error

        message = body.get("message") if isinstance(body, dict) else None
        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, str) or not content.strip():
            raise TranslationProviderError("Ollama returned an empty translation")
        return content.strip()

    def stream(
        self,
        system_prompt: str,
        user_prompt: str,
    ) -> Iterator[TranslationStreamChunk]:
        return OllamaChatStream(
            self._request(system_prompt, user_prompt, stream=True),
            self.config,
        )

    def _request(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        stream: bool,
        temperature: float | None = None,
        format: str | dict | None = None,
        num_predict: int | None = None,
        num_ctx: int | None = None,
    ) -> urllib.request.Request:
        if temperature is not None and not 0 <= temperature <= 2:
            raise ValueError("temperature must be between 0 and 2")
        options: dict[str, int | float] = {
            "temperature": self.config.temperature if temperature is None else temperature,
            "num_ctx": self.config.context_tokens if num_ctx is None else num_ctx,
        }
        if num_predict is not None:
            options["num_predict"] = num_predict
        body = {
            "model": self.config.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "stream": stream,
            "think": False,
            "options": options,
        }
        if format is not None:
            body["format"] = format
        request_body = json.dumps(
            body,
            ensure_ascii=False,
        ).encode("utf-8")
        return urllib.request.Request(
            f"{self.config.base_url}/api/chat",
            data=request_body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )


@dataclass(frozen=True)
class OpenAICompatibleConfig:
    base_url: str = "https://api.openai.com/v1"
    api_key: str = ""
    model: str = "gpt-4o-mini"
    timeout_seconds: int = 600
    temperature: float = 0.3

    @classmethod
    def from_environment(cls) -> OpenAICompatibleConfig:
        return cls(
            base_url=os.getenv("CLOUD_API_BASE_URL", "https://api.openai.com/v1").strip().rstrip("/"),
            api_key=os.getenv("CLOUD_API_KEY", "").strip(),
            model=os.getenv("CLOUD_MODEL", "gpt-4o-mini").strip(),
            timeout_seconds=int(os.getenv("CLOUD_TIMEOUT_SECONDS", "600")),
            temperature=float(os.getenv("CLOUD_TEMPERATURE", "0.3")),
        )


class OpenAICompatibleTranslationProvider:
    """OpenAI Chat Completions-compatible provider with incremental SSE parsing."""

    def __init__(self, config: OpenAICompatibleConfig | None = None) -> None:
        self.config = config or OpenAICompatibleConfig.from_environment()
        if not self.config.base_url or not self.config.model or not self.config.api_key:
            raise ValueError(
                "CLOUD_API_BASE_URL, CLOUD_API_KEY, and CLOUD_MODEL must be configured "
                "when INFERENCE_PROVIDER=openai_compat"
            )
        if self.config.timeout_seconds <= 0:
            raise ValueError("CLOUD_TIMEOUT_SECONDS must be positive")
        if not 0 <= self.config.temperature <= 2:
            raise ValueError("CLOUD_TEMPERATURE must be between 0 and 2")

    @property
    def model_id(self) -> str:
        return self.config.model

    def translate(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        temperature: float | None = None,
        format: str | dict | None = None,
    ) -> str:
        request = self._request(
            system_prompt,
            user_prompt,
            stream=False,
            temperature=temperature,
            format=format,
        )
        try:
            with urllib.request.urlopen(request, timeout=self.config.timeout_seconds) as response:
                body = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            detail = error.read(1000).decode("utf-8", errors="replace")
            raise TranslationProviderError(
                f"OpenAI-compatible provider returned HTTP {error.code}: {detail}"
            ) from error
        except urllib.error.URLError as error:
            raise TranslationProviderError(
                f"Cannot connect to OpenAI-compatible provider at {self.config.base_url}: {error}"
            ) from error
        except TimeoutError as error:
            raise TranslationProviderError("OpenAI-compatible provider request timed out") from error
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise TranslationProviderError("OpenAI-compatible provider returned invalid JSON") from error

        try:
            content = body["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as error:
            raise TranslationProviderError(
                "OpenAI-compatible provider returned an invalid chat completion"
            ) from error
        if not isinstance(content, str) or not content.strip():
            raise TranslationProviderError("OpenAI-compatible provider returned empty content")
        return content.strip()

    def stream(
        self,
        system_prompt: str,
        user_prompt: str,
    ) -> Iterator[TranslationStreamChunk]:
        return OpenAICompatibleChatStream(
            self._request(system_prompt, user_prompt, stream=True),
            self.config,
        )

    def _request(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        stream: bool,
        temperature: float | None = None,
        format: str | dict | None = None,
    ) -> urllib.request.Request:
        if temperature is not None and not 0 <= temperature <= 2:
            raise ValueError("temperature must be between 0 and 2")
        body: dict = {
            "model": self.config.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "stream": stream,
            "temperature": self.config.temperature if temperature is None else temperature,
        }
        if format is not None:
            body["response_format"] = (
                {"type": "json_object"} if format == "json" else format
            )
        return urllib.request.Request(
            f"{self.config.base_url}/chat/completions",
            data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.config.api_key}",
                "Content-Type": "application/json",
                "Accept": "text/event-stream" if stream else "application/json",
            },
            method="POST",
        )


class OpenAICompatibleChatStream(Iterator[TranslationStreamChunk]):
    def __init__(self, request: urllib.request.Request, config: OpenAICompatibleConfig) -> None:
        self._request = request
        self._config = config
        self._response = None
        self._response_lock = threading.Lock()
        self._cancelled = threading.Event()
        self._done = False
        self._saw_text = False

    def __iter__(self) -> OpenAICompatibleChatStream:
        return self

    def __next__(self) -> TranslationStreamChunk:
        if self._done or self._cancelled.is_set():
            raise StopIteration
        response = self._open_response()
        try:
            while True:
                line = response.readline()
                if not line:
                    raise TranslationProviderError(
                        "OpenAI-compatible provider ended the SSE stream before [DONE]"
                    )
                line = line.strip()
                if not line or not line.startswith(b"data:"):
                    continue
                data = line[5:].strip()
                if data == b"[DONE]":
                    self._done = True
                    if not self._saw_text:
                        raise TranslationProviderError(
                            "OpenAI-compatible provider returned an empty stream"
                        )
                    self.close()
                    return TranslationStreamChunk(done=True)
                try:
                    event = json.loads(data.decode("utf-8"))
                    content = event["choices"][0].get("delta", {}).get("content", "")
                except (UnicodeDecodeError, json.JSONDecodeError, KeyError, IndexError, TypeError) as error:
                    raise TranslationProviderError(
                        "OpenAI-compatible provider returned an invalid SSE event"
                    ) from error
                if content is None:
                    continue
                if not isinstance(content, str):
                    raise TranslationProviderError(
                        "OpenAI-compatible provider returned invalid streamed content"
                    )
                if content:
                    self._saw_text = True
                    return TranslationStreamChunk(text=content)
        except StopIteration:
            self.close()
            raise
        except (OSError, TimeoutError, urllib.error.URLError) as error:
            self.close()
            if self._cancelled.is_set():
                raise StopIteration from None
            raise TranslationProviderError(
                "The connection to the OpenAI-compatible provider ended while streaming"
            ) from error
        except Exception:
            self.close()
            raise

    def _open_response(self):
        with self._response_lock:
            if self._cancelled.is_set():
                raise StopIteration
            if self._response is not None:
                return self._response
        try:
            response = urllib.request.urlopen(
                self._request,
                timeout=self._config.timeout_seconds,
            )
        except urllib.error.HTTPError as error:
            detail = error.read(1000).decode("utf-8", errors="replace")
            raise TranslationProviderError(
                f"OpenAI-compatible provider returned HTTP {error.code}: {detail}"
            ) from error
        except (urllib.error.URLError, TimeoutError) as error:
            raise TranslationProviderError(
                f"Cannot connect to OpenAI-compatible provider at {self._config.base_url}: {error}"
            ) from error
        with self._response_lock:
            if self._cancelled.is_set():
                response.close()
                raise StopIteration
            self._response = response
            return response

    def close(self) -> None:
        self._cancelled.set()
        with self._response_lock:
            if self._response is not None:
                self._response.close()
                self._response = None
        self._done = True


def iter_ollama_json_records(chunks: Iterable[bytes]) -> Iterator[dict]:
    """Parse Ollama's newline-delimited JSON even when transport chunks split lines."""
    buffer = bytearray()
    for chunk in chunks:
        buffer.extend(chunk)
        while b"\n" in buffer:
            line, _, remainder = buffer.partition(b"\n")
            buffer = bytearray(remainder)
            if line.strip():
                yield _parse_ollama_json_record(bytes(line))
    if buffer.strip():
        yield _parse_ollama_json_record(bytes(buffer))


def _parse_ollama_json_record(line: bytes) -> dict:
    try:
        record = json.loads(line.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise TranslationProviderError("Ollama returned an invalid streaming response") from error
    if not isinstance(record, dict):
        raise TranslationProviderError("Ollama returned an invalid streaming response")
    return record


def _read_metrics(record: dict) -> TranslationMetrics:
    metric_names = (
        "prompt_eval_count",
        "prompt_eval_duration",
        "eval_count",
        "eval_duration",
        "total_duration",
    )
    values = {}
    for name in metric_names:
        value = record.get(name)
        values[name] = value if isinstance(value, int) and not isinstance(value, bool) else None
    return TranslationMetrics(**values)


class OllamaChatStream(Iterator[TranslationStreamChunk]):
    def __init__(self, request: urllib.request.Request, config: OllamaConfig) -> None:
        self._request = request
        self._config = config
        self._response = None
        self._response_lock = threading.Lock()
        self._cancelled = threading.Event()
        self._done = False
        self._saw_text = False

    def __iter__(self) -> OllamaChatStream:
        return self

    def __next__(self) -> TranslationStreamChunk:
        if self._done or self._cancelled.is_set():
            raise StopIteration
        response = self._open_response()
        try:
            while True:
                line = response.readline()
                if not line:
                    if not self._done:
                        raise TranslationProviderError(
                            "Ollama ended the stream before completing the translation"
                        )
                    raise StopIteration

                record = _parse_ollama_json_record(line)
                message = record.get("message")
                text = message.get("content", "") if isinstance(message, dict) else ""
                if not isinstance(text, str):
                    raise TranslationProviderError("Ollama returned invalid translation content")

                if record.get("done") is True:
                    self._done = True
                    if text:
                        self._saw_text = True
                    if not self._saw_text:
                        raise TranslationProviderError("Ollama returned an empty translation")
                    chunk = TranslationStreamChunk(
                        text=text,
                        metrics=_read_metrics(record),
                        done=True,
                    )
                    self.close()
                    return chunk

                if text:
                    self._saw_text = True
                    return TranslationStreamChunk(text=text)
        except StopIteration:
            self.close()
            raise
        except (OSError, TimeoutError, urllib.error.URLError) as error:
            self.close()
            if self._cancelled.is_set():
                raise StopIteration from None
            if _is_timeout_error(error):
                raise TranslationProviderError(_OLLAMA_TIMEOUT_MESSAGE) from error
            raise LocalModelUnavailable(
                "The connection to Ollama ended while streaming the translation."
            ) from error
        except Exception:
            self.close()
            raise

    def _open_response(self):
        with self._response_lock:
            if self._cancelled.is_set():
                raise StopIteration
            if self._response is not None:
                return self._response

        try:
            response = urllib.request.urlopen(
                self._request,
                timeout=self._config.timeout_seconds,
            )
        except urllib.error.HTTPError as error:
            detail = error.read(1000).decode("utf-8", errors="replace")
            if error.code == 404:
                raise TranslationProviderError(
                    f"Ollama could not find model {self._config.model!r}. "
                    "Pull the model with `ollama pull` and retry."
                ) from error
            raise TranslationProviderError(
                f"Ollama returned HTTP {error.code}: {detail}"
            ) from error
        except TimeoutError as error:
            raise TranslationProviderError(_OLLAMA_TIMEOUT_MESSAGE) from error
        except urllib.error.URLError as error:
            if _is_timeout_error(error):
                raise TranslationProviderError(_OLLAMA_TIMEOUT_MESSAGE) from error
            raise LocalModelUnavailable(
                "Cannot connect to Ollama at "
                f"{self._config.base_url}. Start Ollama and verify the local address."
            ) from error

        with self._response_lock:
            if self._cancelled.is_set():
                response.close()
                raise StopIteration
            self._response = response
            return response

    def close(self) -> None:
        self._cancelled.set()
        with self._response_lock:
            if self._response is not None:
                self._response.close()
                self._response = None
        self._done = True


def _is_timeout_error(error: Exception) -> bool:
    return isinstance(error, TimeoutError) or (
        isinstance(error, urllib.error.URLError)
        and isinstance(error.reason, TimeoutError)
    )
