import json
from typing import Mapping, Sequence
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


OPENROUTER_CHAT_URL = "https://openrouter.ai/api/v1/chat/completions"


class OpenRouterError(Exception):
    """An API or response error that can be shown safely in the app."""


def _error_detail(body: bytes) -> str:
    try:
        payload = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return ""
    error = payload.get("error") if isinstance(payload, dict) else None
    if isinstance(error, dict):
        message = error.get("message")
        if isinstance(message, str):
            return message[:400]
    if isinstance(error, str):
        return error[:400]
    return ""


def get_chat_completion(
    api_key: str,
    model: str,
    messages: Sequence[Mapping[str, str]],
    timeout: int = 60,
) -> str:
    if not api_key.strip():
        raise OpenRouterError("OpenRouter API 키가 설정되지 않았습니다.")
    if not model.strip():
        raise OpenRouterError("OpenRouter 모델 이름이 비어 있습니다.")

    request = Request(
        OPENROUTER_CHAT_URL,
        data=json.dumps(
            {"model": model, "messages": list(messages), "stream": False}
        ).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "X-Title": "Student Counseling Chatbot",
        },
        method="POST",
    )

    try:
        with urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except HTTPError as error:
        detail = _error_detail(error.read())
        message = f"OpenRouter 요청 실패 (HTTP {error.code})"
        if detail:
            message += f": {detail}"
        raise OpenRouterError(message) from error
    except URLError as error:
        raise OpenRouterError(
            f"OpenRouter에 연결할 수 없습니다: {error.reason}"
        ) from error
    except TimeoutError as error:
        raise OpenRouterError("OpenRouter 응답 시간이 초과되었습니다.") from error
    except OSError as error:
        raise OpenRouterError(f"OpenRouter 통신 오류: {error}") from error
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise OpenRouterError("OpenRouter가 올바른 JSON 응답을 반환하지 않았습니다.") from error

    choices = payload.get("choices") if isinstance(payload, dict) else None
    if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
        raise OpenRouterError("OpenRouter 응답에 답변이 포함되어 있지 않습니다.")
    message = choices[0].get("message")
    content = message.get("content") if isinstance(message, dict) else None
    if not isinstance(content, str) or not content.strip():
        raise OpenRouterError("OpenRouter가 빈 답변을 반환했습니다.")
    return content.strip()
