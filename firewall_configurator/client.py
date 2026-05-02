import json
import os
import socket
import time
from dataclasses import dataclass
from functools import lru_cache
from typing import Any, Literal
from urllib import error as urllib_error
from urllib import request as urllib_request
from urllib.parse import urlparse

from pydantic import BaseModel

from .schema_utils import build_safe_response_schema

ProviderName = Literal["gemini", "openai"]
OpenAIApiMode = Literal["auto", "responses", "chat_completions"]

DEFAULT_GEMINI_MODEL_NAME = "gemini-3-flash-preview"
DEFAULT_OPENAI_MODEL_NAME = "gpt-5-mini"
DEFAULT_OPENAI_TIMEOUT_SECONDS = 300.0
DEFAULT_MAX_RETRIES = 3


def _load_env_file() -> None:
    try:
        from dotenv import load_dotenv
    except Exception:
        return

    load_dotenv()


_load_env_file()


@dataclass(frozen=True)
class GenerationRequest:
    system_instruction: str
    user_content: str
    temperature: float = 0.0
    response_schema: type[BaseModel] | None = None
    schema_name: str | None = None


def get_active_provider(model_name: str | None = None) -> ProviderName:
    provider = (os.getenv("LLM_PROVIDER") or "").strip().lower()
    if provider:
        if provider not in {"gemini", "openai"}:
            raise ValueError("LLM_PROVIDER must be either 'gemini' or 'openai'.")
        return provider  # type: ignore[return-value]

    if model_name and _looks_like_openai_model(model_name):
        return "openai"

    if os.getenv("OPENAI_API_KEY") and not os.getenv("GOOGLE_API_KEY"):
        return "openai"

    return "gemini"


def get_default_model_name(provider: ProviderName) -> str:
    if provider == "openai":
        return os.getenv("OPENAI_MODEL_NAME", DEFAULT_OPENAI_MODEL_NAME).strip()
    return os.getenv("GEMINI_MODEL_NAME", DEFAULT_GEMINI_MODEL_NAME).strip()


def call_api_with_retry(
    request_data: GenerationRequest,
    model_name: str | None = None,
    max_retries: int | None = None,
) -> str:
    provider = get_active_provider(model_name=model_name)
    resolved_model_name = model_name or get_default_model_name(provider)
    attempts = max_retries if max_retries is not None else _get_max_retries()

    print(f"[LLM] provider={provider}, model={resolved_model_name}")

    for attempt in range(attempts):
        try:
            return _generate_content(provider, resolved_model_name, request_data)
        except Exception as error:
            error_message = str(error)
            if _is_retryable_error(error_message) and attempt < attempts - 1:
                wait_time = (attempt + 1) * 5
                print(
                    f"Cloud model service is busy or interrupted. Waiting {wait_time}s "
                    f"before retry {attempt + 2}/{attempts}..."
                )
                time.sleep(wait_time)
                continue

            return json.dumps(
                {"error": f"Fatal API error: {error_message}"},
                ensure_ascii=False,
            )

    return json.dumps(
        {"error": "The service stayed unavailable after all retries. Pipeline stopped."},
        ensure_ascii=False,
    )


@lru_cache(maxsize=1)
def _get_gemini_client() -> Any:
    api_key = os.getenv("GOOGLE_API_KEY")
    if not api_key:
        raise ValueError(
            "Gemini backend selected, but GOOGLE_API_KEY is missing."
        )

    try:
        from google import genai
    except Exception as error:
        raise RuntimeError(
            "Gemini backend is unavailable. Install `google-genai` first."
        ) from error

    return genai.Client(api_key=api_key)


def _generate_content(
    provider: ProviderName,
    model_name: str,
    request_data: GenerationRequest,
) -> str:
    if provider == "openai":
        return _generate_with_openai(model_name, request_data)
    return _generate_with_gemini(model_name, request_data)


def _generate_with_gemini(
    model_name: str,
    request_data: GenerationRequest,
) -> str:
    try:
        from google.genai import types
    except Exception as error:
        raise RuntimeError(
            "Gemini backend is unavailable. Install `google-genai` first."
        ) from error

    config_kwargs: dict[str, Any] = {
        "system_instruction": request_data.system_instruction,
        "temperature": request_data.temperature,
    }

    if request_data.response_schema is not None:
        config_kwargs["response_mime_type"] = "application/json"
        config_kwargs["response_schema"] = build_safe_response_schema(
            request_data.response_schema
        )

    config = types.GenerateContentConfig(**config_kwargs)
    response = _get_gemini_client().models.generate_content(
        model=model_name,
        contents=[request_data.user_content],
        config=config,
    )
    return response.text


def _generate_with_openai(
    model_name: str,
    request_data: GenerationRequest,
) -> str:
    api_mode = _get_openai_api_mode()

    if api_mode == "responses":
        return _generate_with_openai_responses(model_name, request_data)

    if api_mode == "chat_completions":
        return _generate_with_chat_completions(model_name, request_data)

    try:
        return _generate_with_openai_responses(model_name, request_data)
    except Exception as error:
        if not _should_fallback_to_chat_completions(str(error)):
            raise

        print(
            "[LLM] /responses is unavailable or incompatible. "
            "Falling back to /chat/completions."
        )
        return _generate_with_chat_completions(model_name, request_data)


def _generate_with_openai_responses(
    model_name: str,
    request_data: GenerationRequest,
) -> str:
    api_key = _get_openai_api_key()
    payload: dict[str, Any] = {
        "model": model_name,
        "instructions": request_data.system_instruction,
        "input": request_data.user_content,
        "temperature": request_data.temperature,
    }

    if request_data.response_schema is not None:
        payload["text"] = {
            "format": {
                "type": "json_schema",
                "name": request_data.schema_name or "structured_output",
                "schema": build_safe_response_schema(request_data.response_schema),
                "strict": True,
            }
        }

    response_payload = _post_openai_request("/responses", payload, api_key)
    return _extract_openai_output_text(response_payload)


def _generate_with_chat_completions(
    model_name: str,
    request_data: GenerationRequest,
) -> str:
    api_key = _get_openai_api_key()

    if request_data.response_schema is None:
        payload = {
            "model": model_name,
            "messages": _build_chat_messages(
                request_data.system_instruction,
                request_data.user_content,
            ),
            "temperature": request_data.temperature,
        }
        response_payload = _post_openai_request(
            "/chat/completions",
            payload,
            api_key,
        )
        return _extract_chat_completions_text(response_payload)

    try:
        payload = {
            "model": model_name,
            "messages": _build_chat_messages(
                request_data.system_instruction,
                request_data.user_content,
            ),
            "temperature": request_data.temperature,
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": request_data.schema_name or "structured_output",
                    "schema": build_safe_response_schema(request_data.response_schema),
                    "strict": True,
                },
            },
        }
        response_payload = _post_openai_request(
            "/chat/completions",
            payload,
            api_key,
        )
        return _extract_chat_completions_text(response_payload)
    except Exception as error:
        if not _should_fallback_to_prompt_json(str(error)):
            raise

        print(
            "[LLM] chat.completions structured output is unavailable. "
            "Falling back to prompt-guided JSON generation."
        )
        return _generate_with_prompt_guided_json_chat(model_name, request_data, api_key)


def _generate_with_prompt_guided_json_chat(
    model_name: str,
    request_data: GenerationRequest,
    api_key: str,
) -> str:
    enhanced_system_instruction = _build_prompt_guided_json_instruction(
        request_data.system_instruction,
        request_data.response_schema,
        request_data.schema_name,
    )
    payload = {
        "model": model_name,
        "messages": _build_chat_messages(
            enhanced_system_instruction,
            request_data.user_content,
        ),
        "temperature": request_data.temperature,
    }
    response_payload = _post_openai_request("/chat/completions", payload, api_key)
    return _strip_markdown_code_fence(_extract_chat_completions_text(response_payload))


def _post_openai_request(
    endpoint: str,
    payload: dict[str, Any],
    api_key: str,
) -> dict[str, Any]:
    base_url = _get_openai_base_url()
    timeout_seconds = _get_openai_timeout_seconds()
    request = urllib_request.Request(
        url=f"{base_url}{endpoint}",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )

    try:
        with urllib_request.urlopen(request, timeout=timeout_seconds) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib_error.HTTPError as error:
        body = error.read().decode("utf-8", errors="ignore")
        message = _extract_openai_error_message(body) or body or str(error)
        if error.code in {408, 409, 429, 500, 502, 503, 504}:
            raise RuntimeError(f"{error.code} {message}") from error
        raise RuntimeError(f"OpenAI HTTP {error.code}: {message}") from error
    except (urllib_error.URLError, TimeoutError, socket.timeout) as error:
        raise RuntimeError(
            f"OpenAI network error after {timeout_seconds}s timeout: {error}"
        ) from error


def _extract_openai_output_text(response_payload: dict[str, Any]) -> str:
    if response_payload.get("error"):
        error_payload = response_payload["error"]
        if isinstance(error_payload, dict):
            raise RuntimeError(error_payload.get("message", "Unknown OpenAI error."))
        raise RuntimeError(str(error_payload))

    texts: list[str] = []

    for item in response_payload.get("output", []):
        if item.get("type") != "message":
            continue

        for content in item.get("content", []):
            content_type = content.get("type")
            if content_type == "output_text":
                text = content.get("text", "")
                if text:
                    texts.append(text)
            elif content_type == "refusal":
                raise RuntimeError(content.get("refusal", "The request was refused."))

    output_text = "".join(texts).strip()
    if output_text:
        return output_text

    status = response_payload.get("status")
    if status and status != "completed":
        raise RuntimeError(f"OpenAI response status is {status}.")

    raise RuntimeError("OpenAI response did not contain text output.")


def _extract_chat_completions_text(response_payload: dict[str, Any]) -> str:
    if response_payload.get("error"):
        error_payload = response_payload["error"]
        if isinstance(error_payload, dict):
            raise RuntimeError(error_payload.get("message", "Unknown OpenAI error."))
        raise RuntimeError(str(error_payload))

    choices = response_payload.get("choices") or []
    if not choices:
        raise RuntimeError("Chat completions response did not contain choices.")

    message = choices[0].get("message", {})
    if message.get("refusal"):
        raise RuntimeError(message["refusal"])

    content = message.get("content", "")
    if isinstance(content, str):
        text = content.strip()
        if text:
            return text

    if isinstance(content, list):
        texts: list[str] = []
        for item in content:
            if isinstance(item, str):
                texts.append(item)
                continue
            if not isinstance(item, dict):
                continue

            item_type = item.get("type")
            if item_type in {"text", "output_text"}:
                text_value = item.get("text", "")
                if isinstance(text_value, dict):
                    text_value = text_value.get("value", "")
                if text_value:
                    texts.append(str(text_value))

        text = "".join(texts).strip()
        if text:
            return text

    raise RuntimeError("Chat completions response did not contain text output.")


def _extract_openai_error_message(response_body: str) -> str | None:
    try:
        payload = json.loads(response_body)
    except json.JSONDecodeError:
        return None

    error_payload = payload.get("error")
    if isinstance(error_payload, dict):
        return error_payload.get("message")
    if error_payload is not None:
        return str(error_payload)
    return None


def _build_chat_messages(
    system_instruction: str,
    user_content: str,
) -> list[dict[str, str]]:
    return [
        {"role": "system", "content": system_instruction},
        {"role": "user", "content": user_content},
    ]


def _build_prompt_guided_json_instruction(
    system_instruction: str,
    response_schema: type[BaseModel] | None,
    schema_name: str | None,
) -> str:
    if response_schema is None:
        return system_instruction

    schema_json = json.dumps(
        build_safe_response_schema(response_schema),
        ensure_ascii=False,
        indent=2,
    )
    return (
        f"{system_instruction}\n\n"
        "Return exactly one valid JSON object.\n"
        "Do not include markdown fences, explanations, or extra text.\n"
        f"Schema name: {schema_name or 'structured_output'}\n"
        "The JSON must conform to this schema:\n"
        f"{schema_json}"
    )


def _strip_markdown_code_fence(text: str) -> str:
    stripped = text.strip()
    if stripped.startswith("```"):
        lines = stripped.splitlines()
        if lines:
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        return "\n".join(lines).strip()
    return stripped


def _get_openai_api_key() -> str:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise ValueError("OpenAI backend selected, but OPENAI_API_KEY is missing.")
    return api_key


def _get_openai_base_url() -> str:
    raw_base_url = (
        os.getenv("OPENAI_API_BASE")
        or os.getenv("OPENAI_BASE_URL")
        or "https://api.openai.com/v1"
    ).strip()

    if raw_base_url.endswith("/responses"):
        return raw_base_url[: -len("/responses")]

    parsed = urlparse(raw_base_url)
    if parsed.path in {"", "/"}:
        return raw_base_url.rstrip("/") + "/v1"

    return raw_base_url.rstrip("/")


def _get_openai_api_mode() -> OpenAIApiMode:
    mode = (os.getenv("OPENAI_API_MODE") or "auto").strip().lower()
    if mode not in {"auto", "responses", "chat_completions"}:
        raise ValueError(
            "OPENAI_API_MODE must be one of: auto, responses, chat_completions."
        )
    return mode  # type: ignore[return-value]


def _get_openai_timeout_seconds() -> float:
    raw_timeout = (os.getenv("OPENAI_TIMEOUT_SECONDS") or "").strip()
    if not raw_timeout:
        return DEFAULT_OPENAI_TIMEOUT_SECONDS

    try:
        timeout_seconds = float(raw_timeout)
    except ValueError:
        return DEFAULT_OPENAI_TIMEOUT_SECONDS

    if timeout_seconds <= 0:
        return DEFAULT_OPENAI_TIMEOUT_SECONDS

    return timeout_seconds


def _get_max_retries() -> int:
    raw_retries = (os.getenv("LLM_MAX_RETRIES") or "").strip()
    if not raw_retries:
        return DEFAULT_MAX_RETRIES

    try:
        retries = int(raw_retries)
    except ValueError:
        return DEFAULT_MAX_RETRIES

    return max(1, retries)


def _looks_like_openai_model(model_name: str) -> bool:
    lowered = model_name.strip().lower()
    return lowered.startswith(("gpt-", "o1", "o3", "o4"))


def _is_retryable_error(error_message: str) -> bool:
    lowered = error_message.lower()
    retry_markers = (
        "408",
        "409",
        "429",
        "500",
        "502",
        "503",
        "504",
        "rate limit",
        "temporarily unavailable",
        "timeout",
        "timed out",
        "deadline exceeded",
        "connection reset",
        "broken pipe",
        "eof",
        "context canceled",
        "context cancelled",
        "client disconnected",
        "request canceled",
    )
    return any(marker in lowered for marker in retry_markers)


def _should_fallback_to_chat_completions(error_message: str) -> bool:
    lowered = error_message.lower()
    fallback_markers = (
        "/responses",
        "responses endpoint",
        "unsupported endpoint",
        "unknown endpoint",
        "not implemented",
        "not found",
        "404",
        "405",
        "501",
        "unsupported api",
        "does not support responses",
        "response_format",
        "json_schema",
        "structured output",
    )
    return any(marker in lowered for marker in fallback_markers)


def _should_fallback_to_prompt_json(error_message: str) -> bool:
    lowered = error_message.lower()
    fallback_markers = (
        "response_format",
        "json_schema",
        "structured output",
        "unsupported parameter",
        "invalid parameter",
        "schema",
        "strict",
        "not implemented",
        "not supported",
    )
    return any(marker in lowered for marker in fallback_markers)
