import json
import os
from datetime import datetime
from typing import Any

import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError

from html_chat_ui import mount_chat_ui
from openrouter_client import OpenRouterError, get_chat_completion


st.set_page_config(
    page_title="학생 진로 상담 챗봇",
    page_icon=":material/school:",
    layout="wide",
)

MODES = {"career": "진로 상담", "general": "일반 AI 대화"}
PROFILE_LIMITS = {
    "desired_department": 120,
    "strong_subjects": 120,
    "activity_keywords": 500,
    "current_concern": 500,
}
MAX_QUESTION_LENGTH = 4000
MAX_CONTEXT_MESSAGES = 20


def get_setting(name: str, default: str = "") -> str:
    value = os.environ.get(name)
    if value:
        return value.strip()
    try:
        value = st.secrets.get(name)
        nested_name = {
            "OPENROUTER_API_KEY": "api_key",
            "OPENROUTER_MODEL": "model",
        }.get(name)
        if not value and nested_name and "openrouter" in st.secrets:
            value = st.secrets["openrouter"].get(nested_name)
    except StreamlitSecretNotFoundError:
        value = None
    return str(value).strip() if value else default


def validate_profile(value: Any) -> dict[str, str]:
    if not isinstance(value, dict):
        raise ValueError("프로필 형식이 올바르지 않습니다.")

    profile: dict[str, str] = {}
    for field, max_length in PROFILE_LIMITS.items():
        field_value = value.get(field, "")
        if not isinstance(field_value, str):
            raise ValueError("프로필 입력값은 모두 문자여야 합니다.")
        if len(field_value) > max_length:
            raise ValueError(f"프로필 항목은 {max_length}자 이내로 입력해 주세요.")
        profile[field] = field_value.strip()
    return profile


def make_system_prompt(mode: str, profile: dict[str, str]) -> str:
    if mode == "general":
        return (
            "당신은 학생을 돕는 친절한 한국어 AI 도우미입니다. "
            "정확하고 이해하기 쉽게 답하고, 확실하지 않은 내용은 불확실하다고 밝혀주세요. "
            "의료·심리 진단을 내리지 말고, 위험하거나 힘든 상황은 신뢰할 수 있는 어른이나 "
            "전문기관에 도움을 요청하도록 안내하세요."
        )

    prompt = (
        "당신은 학생의 진로 탐색을 돕는 한국어 상담 도우미입니다. "
        "학생의 관심과 선택을 존중하고, 단정하거나 진로를 대신 결정하지 말고, "
        "실행 가능한 선택지와 다음 단계를 제안하세요. 입시 결과나 직업 전망을 보장하지 마세요. "
        "의료·심리 진단은 하지 말고, 위기 상황이나 즉각적인 위험이 드러나면 믿을 수 있는 어른, "
        "학교 상담교사 또는 지역 긴급기관에 즉시 도움을 요청하도록 안내하세요."
    )
    if any(profile.values()):
        prompt += "\n학생이 제공한 진로 참고 정보:\n" + json.dumps(
            profile, ensure_ascii=False
        )
    return prompt


def current_time() -> str:
    return datetime.now().astimezone().strftime("%Y-%m-%d %H:%M")


st.session_state.setdefault("chat_mode", "career")
st.session_state.setdefault(
    "profile", {field: "" for field in PROFILE_LIMITS}
)
st.session_state.setdefault(
    "conversations", {mode: [] for mode in MODES}
)
st.session_state.setdefault(
    "ui_status",
    {
        mode: {
            "chat": "",
            "chat_error": False,
            "profile": "",
        }
        for mode in MODES
    },
)

mode = st.session_state["chat_mode"]
if mode not in MODES:
    mode = "career"
    st.session_state["chat_mode"] = mode

api_key = get_setting("OPENROUTER_API_KEY")
model = get_setting("OPENROUTER_MODEL", "openrouter/free")
status = st.session_state["ui_status"][mode]
if not api_key:
    status["chat"] = "OpenRouter API 키를 Streamlit Secrets에 설정해 주세요."
    status["chat_error"] = True
elif status["chat"] == "OpenRouter API 키를 Streamlit Secrets에 설정해 주세요.":
    status["chat"] = ""
    status["chat_error"] = False

component_result = mount_chat_ui(
    mode=mode,
    messages=st.session_state["conversations"][mode],
    profile=st.session_state["profile"],
    api_key_ready=bool(api_key),
    chat_status=status["chat"],
    chat_error=status["chat_error"],
    profile_status=status["profile"],
    model=model,
)

action = component_result.action
if isinstance(action, dict):
    action_type = action.get("type")
    rerun = False

    if action_type == "navigate":
        next_mode = action.get("mode")
        if next_mode in MODES:
            st.session_state["chat_mode"] = next_mode
            rerun = True
    elif action_type == "save_profile" and mode == "career":
        try:
            st.session_state["profile"] = validate_profile(action.get("profile"))
        except ValueError as error:
            status["profile"] = str(error)
        else:
            status["profile"] = "프로필을 현재 세션에 저장했습니다."
        rerun = True
    elif action_type == "clear":
        st.session_state["conversations"][mode] = []
        status["chat"] = ""
        status["chat_error"] = False
        rerun = True
    elif action_type == "send":
        question = action.get("question")
        if not isinstance(question, str) or not question.strip():
            status["chat"] = "질문을 입력해 주세요."
            status["chat_error"] = True
            rerun = True
        elif len(question) > MAX_QUESTION_LENGTH:
            status["chat"] = f"질문은 {MAX_QUESTION_LENGTH}자 이내로 입력해 주세요."
            status["chat_error"] = True
            rerun = True
        elif not api_key:
            status["chat"] = "OpenRouter API 키를 Streamlit Secrets에 설정해 주세요."
            status["chat_error"] = True
            rerun = True
        else:
            try:
                if mode == "career":
                    profile = validate_profile(action.get("profile"))
                    st.session_state["profile"] = profile
                else:
                    profile = {field: "" for field in PROFILE_LIMITS}
            except ValueError as error:
                status["chat"] = str(error)
                status["chat_error"] = True
                rerun = True
            else:
                question = question.strip()
                messages = st.session_state["conversations"][mode]
                messages.append(
                    {"role": "user", "content": question, "time": current_time()}
                )
                context = [
                    {"role": item["role"], "content": item["content"]}
                    for item in messages
                    if item.get("role") in ("user", "assistant")
                ][-MAX_CONTEXT_MESSAGES:]
                try:
                    answer = get_chat_completion(
                        api_key=api_key,
                        model=model,
                        messages=[
                            {
                                "role": "system",
                                "content": make_system_prompt(mode, profile),
                            },
                            *context,
                        ],
                    )
                except OpenRouterError as error:
                    status["chat"] = str(error)
                    status["chat_error"] = True
                else:
                    messages.append(
                        {
                            "role": "assistant",
                            "content": answer,
                            "time": current_time(),
                        }
                    )
                    status["chat"] = ""
                    status["chat_error"] = False
                rerun = True

    if rerun:
        st.rerun()
