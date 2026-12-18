import json
import os

import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError

from openrouter_client import OpenRouterError, get_chat_completion


st.set_page_config(page_title="학생 진로 상담 챗봇", page_icon=":material/school:", layout="centered")

MODES = ("진로 상담", "일반 대화")
PROFILE_FIELDS = {
    "desired_department": "희망 학과 또는 관심 분야",
    "strong_subjects": "강점 과목",
    "activity_keywords": "활동 및 동아리 키워드",
    "current_concern": "현재 고민",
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


def make_system_prompt(mode: str, profile: dict[str, str]) -> str:
    if mode == "일반 대화":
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
    if any(value.strip() for value in profile.values()):
        prompt += "\n학생이 제공한 진로 참고 정보:\n" + json.dumps(
            profile, ensure_ascii=False
        )
    return prompt


def transcript_text(messages: list[dict[str, str]]) -> str:
    names = {"user": "학생", "assistant": "상담 도우미", "error": "오류"}
    return "\n\n".join(
        f"{names.get(message['role'], '메시지')}\n{message['content']}"
        for message in messages
    )


st.session_state.setdefault(
    "profile", {field: "" for field in PROFILE_FIELDS}
)
st.session_state.setdefault(
    "chat_sessions", {mode: [] for mode in MODES}
)
for field in PROFILE_FIELDS:
    st.session_state.setdefault(
        f"profile_input_{field}", st.session_state["profile"].get(field, "")
    )

api_key = get_setting("OPENROUTER_API_KEY")
model = get_setting("OPENROUTER_MODEL", "openrouter/free")

with st.sidebar:
    st.title("상담 설정")
    mode = st.segmented_control(
        "대화 종류", MODES, default=MODES[0], key="mode"
    )
    if mode is None:
        mode = MODES[0]

    if api_key:
        st.success("OpenRouter API 키가 설정되었습니다.")
    else:
        st.warning(
            "API 키가 없습니다. Streamlit Cloud의 앱 설정 → Secrets에 "
            "`OPENROUTER_API_KEY`를 등록하세요.",
            title="API 연결 필요",
        )
    st.caption(f"모델: `{model}`")

    if mode == "진로 상담":
        with st.expander("진로 프로필", expanded=True):
            st.caption("프로필은 현재 접속 세션에만 보관됩니다.")
            with st.form("profile_form"):
                for field, label in PROFILE_FIELDS.items():
                    if field in ("activity_keywords", "current_concern"):
                        st.text_area(
                            label,
                            key=f"profile_input_{field}",
                            max_chars=500,
                        )
                    else:
                        st.text_input(
                            label,
                            key=f"profile_input_{field}",
                            max_chars=120,
                        )
                save_profile = st.form_submit_button(
                    "프로필 저장", width="stretch"
                )
            if save_profile:
                st.session_state["profile"] = {
                    field: st.session_state[f"profile_input_{field}"].strip()
                    for field in PROFILE_FIELDS
                }
                st.success("프로필을 현재 세션에 저장했습니다.")
            st.caption("진로 상담 요청에만 이 프로필이 모델로 전송됩니다.")

messages = st.session_state["chat_sessions"].setdefault(mode, [])

st.title("학생 진로 상담 챗봇")
st.caption(
    "진로 고민을 정리하고 다음 선택지를 함께 살펴봅니다. "
    "AI 답변은 참고용이며 중요한 결정은 선생님·보호자와도 상의하세요."
)
st.info(
    "대화와 진로 프로필은 답변 생성을 위해 OpenRouter 및 선택된 모델 제공자에게 전송됩니다. "
    "실명, 학번, 연락처 등 개인정보나 민감한 상담 내용은 입력하지 마세요. "
    "대화는 서버 메모리에 현재 접속 세션 동안만 보관되며 파일이나 데이터베이스에는 "
    "저장되지 않습니다. 세션이 끝나거나 앱이 재시작되면 사라집니다."
)

for message in messages:
    with st.chat_message(message["role"] if message["role"] != "error" else "assistant"):
        if message["role"] == "error":
            st.error(message["content"])
        else:
            st.markdown(message["content"])

if not messages:
    if mode == "진로 상담":
        st.markdown(
            "예를 들어 **관심 분야를 찾는 방법**, **강점 과목과 학과 연결하기**, "
            "**진로 선택지를 비교하는 기준**을 물어보세요."
        )
    else:
        st.markdown("학습이나 일상에 관한 질문을 편하게 입력해 보세요.")

prompt = st.chat_input(
    "질문을 입력하세요. 이름·학번 등 개인정보는 입력하지 마세요."
)
if prompt:
    question = prompt.strip()
    if not question:
        st.warning("질문을 입력해 주세요.")
    elif len(question) > MAX_QUESTION_LENGTH:
        st.error(f"질문은 {MAX_QUESTION_LENGTH}자 이내로 입력해 주세요.")
    elif not api_key:
        st.error("OpenRouter API 키를 설정한 뒤 다시 질문해 주세요.")
    else:
        messages.append({"role": "user", "content": question})
        with st.chat_message("user"):
            st.markdown(question)

        with st.chat_message("assistant"):
            with st.spinner("답변을 작성하고 있습니다."):
                context = [
                    {"role": item["role"], "content": item["content"]}
                    for item in messages
                    if item["role"] in ("user", "assistant")
                ][-MAX_CONTEXT_MESSAGES:]
                try:
                    answer = get_chat_completion(
                        api_key=api_key,
                        model=model,
                        messages=[
                            {
                                "role": "system",
                                "content": make_system_prompt(
                                    mode, st.session_state["profile"]
                                ),
                            },
                            *context,
                        ],
                    )
                except OpenRouterError as error:
                    st.error(str(error))
                    messages.append({"role": "error", "content": str(error)})
                else:
                    st.markdown(answer)
                    messages.append({"role": "assistant", "content": answer})

with st.sidebar:
    st.download_button(
        "현재 대화 다운로드",
        data=transcript_text(messages),
        file_name="student_counseling_chat.txt",
        mime="text/plain; charset=utf-8",
        disabled=not messages,
        width="stretch",
    )
    if st.button("현재 대화 지우기", width="stretch", disabled=not messages):
        st.session_state["chat_sessions"][mode] = []
        st.rerun()
