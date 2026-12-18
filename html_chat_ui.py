import re
from pathlib import Path
from typing import Any

import streamlit as st


BASE_DIR = Path(__file__).resolve().parent
STREAMLIT_FULLSCREEN_STYLE = """
<style>
  html, body, #root {
    width: 100%;
    height: 100%;
    margin: 0;
    overflow: hidden;
    background: #09090b;
  }
  [data-testid="stAppViewContainer"] {
    height: 100dvh;
    min-height: 0;
    overflow: hidden;
    background: #09090b;
  }
  [data-testid="stHeader"], [data-testid="stToolbar"], footer {
    display: none !important;
  }
  [data-testid="stMain"] {
    height: 100dvh;
    min-height: 0;
    overflow: hidden;
    padding: 0;
  }
  [data-testid="stMainBlockContainer"] {
    width: 100%;
    max-width: none;
    height: 100dvh;
    min-height: 0;
    margin: 0;
    padding: 0;
    overflow: hidden;
  }
  [data-testid="stVerticalBlock"] {
    height: 100%;
    gap: 0;
  }
</style>
"""

COMPONENT_JS = """
export default function (component) {
  const { data, parentElement, setTriggerValue } = component
  const mode = data.mode
  const career = mode === "career"
  const byId = (id) => parentElement.querySelector(`#${id}`)
  const messagesElement = byId("messages")
  const emptyState = byId("empty-state")
  const questionInput = byId("question")
  const sendButton = byId("send-button")
  const chatForm = byId("chat-form")
  const chatStatus = byId("chat-status")
  const clearButton = byId("clear-history")
  const downloadButton = byId("download-history")
  if (!messagesElement || !questionInput || !chatForm) return

  const messages = Array.isArray(data.messages) ? data.messages : []
  let busy = false

  function setStatus(element, message, isError = false) {
    if (!element) return
    element.textContent = message || ""
    element.classList.toggle("error", isError)
  }

  function addMessage(role, content, time) {
    const bubble = document.createElement("div")
    bubble.className = `message ${role}`
    bubble.textContent = content
    if (time) {
      const timeElement = document.createElement("span")
      timeElement.className = "message-time"
      timeElement.textContent = time
      bubble.append(timeElement)
    }
    messagesElement.append(bubble)
  }

  messagesElement.querySelectorAll(".message, .typing").forEach((item) => item.remove())
  messages.forEach((message) => {
    if (message && (message.role === "user" || message.role === "assistant")) {
      addMessage(message.role, String(message.content || ""), String(message.time || ""))
    }
  })
  if (emptyState) emptyState.hidden = messages.length > 0
  messagesElement.scrollTop = messagesElement.scrollHeight

  if (career) {
    const studentId = byId("student-id")
    const studentName = byId("student-name")
    const lookupButton = byId("lookup-student")
    const profileForm = byId("profile-form")
    const profileStatus = byId("profile-status")
    const profile = data.profile || {}

    if (studentId) {
      studentId.disabled = true
      studentId.placeholder = "개인정보 보호를 위해 사용하지 않습니다"
      const label = parentElement.querySelector('label[for="student-id"]')
      if (label) label.textContent = "학번 (사용 안 함)"
    }
    if (studentName) {
      studentName.disabled = true
      studentName.placeholder = "개인정보 보호를 위해 사용하지 않습니다"
      const label = parentElement.querySelector('label[for="student-name"]')
      if (label) label.textContent = "이름 (사용 안 함)"
    }
    if (lookupButton) {
      lookupButton.disabled = true
      lookupButton.title = "학생 식별정보는 조회하거나 저장하지 않습니다."
      const textNode = Array.from(lookupButton.childNodes).find(
        (node) => node.nodeType === Node.TEXT_NODE && node.textContent.trim()
      )
      if (textNode) textNode.textContent = " 미사용"
    }
    if (profileForm) {
      for (const [field, value] of Object.entries(profile)) {
        const input = profileForm.elements.namedItem(field)
        if (input && input.value !== value) input.value = value
      }
      profileForm.onsubmit = (event) => {
        event.preventDefault()
        const nextProfile = Object.fromEntries(new FormData(profileForm).entries())
        setStatus(profileStatus, "프로필 저장 중...")
        setTriggerValue("action", { type: "save_profile", profile: nextProfile })
      }
    }
    const saveButton = profileForm && profileForm.querySelector('button[type="submit"]')
    if (saveButton) {
      const textNode = Array.from(saveButton.childNodes).find(
        (node) => node.nodeType === Node.TEXT_NODE && node.textContent.trim()
      )
      if (textNode) textNode.textContent = " 프로필 저장"
    }
    if (emptyState) {
      const heading = emptyState.querySelector("strong")
      const description = emptyState.querySelector("p")
      if (heading) heading.textContent = "프로필을 입력하고 상담을 시작하세요"
      if (description) {
        description.textContent =
          "프로필과 상담 기록은 현재 접속 세션에만 보관됩니다. 학번이나 이름은 입력하지 마세요."
      }
    }
    setStatus(
      profileStatus,
      data.profile_status ||
        "학번·이름은 사용하지 않습니다. 프로필은 이 세션에서만 보관됩니다."
    )
  }

  const chatMessage = !data.api_key_ready
    ? "OpenRouter API 키를 Streamlit Secrets에 설정해 주세요."
    : data.chat_status || ""
  setStatus(chatStatus, chatMessage, !data.api_key_ready || Boolean(data.chat_error))

  function collectProfile() {
    if (!career) return undefined
    const profileForm = byId("profile-form")
    return profileForm
      ? Object.fromEntries(new FormData(profileForm).entries())
      : {}
  }

  function showLoading() {
    if (emptyState) emptyState.hidden = true
    const typing = document.createElement("div")
    typing.className = "typing"
    typing.setAttribute("aria-label", "답변 작성 중")
    for (let index = 0; index < 3; index += 1) {
      typing.append(document.createElement("span"))
    }
    messagesElement.append(typing)
    messagesElement.scrollTop = messagesElement.scrollHeight
  }

  function sendQuestion(text) {
    const question = text.trim()
    if (!question || busy) return
    if (!data.api_key_ready) {
      setStatus(chatStatus, "OpenRouter API 키를 Streamlit Secrets에 설정해 주세요.", true)
      return
    }
    busy = true
    questionInput.value = ""
    if (sendButton) sendButton.disabled = true
    if (clearButton) clearButton.disabled = true
    addMessage("user", question, "")
    showLoading()
    setStatus(chatStatus, "답변을 기다리는 중입니다.")
    setTriggerValue("action", {
      type: "send",
      question,
      profile: collectProfile(),
    })
  }

  chatForm.onsubmit = (event) => {
    event.preventDefault()
    sendQuestion(questionInput.value)
  }
  questionInput.onkeydown = (event) => {
    if (event.isComposing || event.keyCode === 229) return
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault()
      sendQuestion(questionInput.value)
    }
  }
  parentElement.querySelectorAll(".quick-questions button").forEach((button) => {
    button.onclick = () => sendQuestion(button.dataset.question || "")
  })

  if (downloadButton) {
    downloadButton.onclick = () => {
      if (!messages.length) {
        setStatus(chatStatus, "저장할 대화 기록이 없습니다.", true)
        return
      }
      const speaker = career ? "상담 챗봇" : "AI"
      const text = messages
        .map((message) => {
          const name = message.role === "user" ? "나" : speaker
          const time = message.time ? ` (${message.time})` : ""
          return `[${name}]${time}\\n${message.content}`
        })
        .join("\\n\\n")
      const blob = new Blob(["\\ufeff", text], { type: "text/plain;charset=utf-8" })
      const url = URL.createObjectURL(blob)
      const link = document.createElement("a")
      link.href = url
      link.download = career ? "counsel_history.txt" : "ai_chat_history.txt"
      link.click()
      URL.revokeObjectURL(url)
      setStatus(chatStatus, "대화 기록을 저장했습니다.")
    }
  }

  if (clearButton) {
    clearButton.disabled = busy || messages.length === 0
    clearButton.onclick = () => {
      if (busy || !messages.length) return
      if (!confirm("현재 세션의 대화 기록을 지울까요?")) return
      busy = true
      setStatus(chatStatus, "대화 기록을 지우는 중입니다.")
      setTriggerValue("action", { type: "clear" })
    }
  }

  if (sendButton) sendButton.disabled = busy || !data.api_key_ready

  parentElement.querySelectorAll(".nav-link").forEach((link) => {
    const nextMode = link.getAttribute("href") === "/counsel" ? "career" : "general"
    const active = nextMode === mode
    link.classList.toggle("active", active)
    if (active) link.setAttribute("aria-current", "page")
    else link.removeAttribute("aria-current")
    link.onclick = (event) => {
      event.preventDefault()
      if (nextMode !== mode) {
        setTriggerValue("action", { type: "navigate", mode: nextMode })
      }
    }
  })
}
"""


def load_html_view(filename: str) -> tuple[str, str]:
    document = (BASE_DIR / filename).read_text(encoding="utf-8")
    head_match = re.search(r"<head\b[^>]*>(.*?)</head>", document, re.IGNORECASE | re.DOTALL)
    body_match = re.search(r"<body\b[^>]*>(.*?)</body>", document, re.IGNORECASE | re.DOTALL)
    if not head_match or not body_match:
        raise ValueError(f"{filename} must contain head and body sections")

    style_match = re.search(
        r"<style\b[^>]*>(.*?)</style>",
        head_match.group(1),
        re.IGNORECASE | re.DOTALL,
    )
    if not style_match:
        raise ValueError(f"{filename} must contain an inline stylesheet")

    font_imports = []
    for link in re.findall(r"<link\b[^>]*>", head_match.group(1), re.IGNORECASE):
        if not re.search(r'\brel=["\']stylesheet["\']', link, re.IGNORECASE):
            continue
        href = re.search(r'\bhref=["\']([^"\']+)["\']', link, re.IGNORECASE)
        if href:
            font_imports.append(f'@import url("{href.group(1)}");')

    markup = re.sub(
        r"<script\b[^>]*>.*?</script>",
        "",
        body_match.group(1),
        flags=re.IGNORECASE | re.DOTALL,
    )
    markup = re.sub(
        r"\s+on[a-z]+\s*=\s*(?:\"[^\"]*\"|'[^']*')",
        "",
        markup,
        flags=re.IGNORECASE,
    )

    css = style_match.group(1)
    css = re.sub(r"(?m)^(\s*):root\s*{", r"\1:host {", css, count=1)
    css = re.sub(r"(?m)^(\s*)body\s*{", r"\1:host {", css, count=1)
    if font_imports:
        css = "\n".join(font_imports) + "\n" + css
    return markup, (
        ":host { display: block; width: 100%; height: 100dvh; "
        "min-height: 0; max-height: 100dvh; overflow: hidden; }\n"
        + css
    )


GENERAL_HTML, GENERAL_CSS = load_html_view("index.html")
CAREER_HTML, CAREER_CSS = load_html_view("main.html")

GENERAL_COMPONENT = st.components.v2.component(
    "student_general_chat",
    html=GENERAL_HTML,
    css=GENERAL_CSS,
    js=COMPONENT_JS,
)
CAREER_COMPONENT = st.components.v2.component(
    "student_career_chat",
    html=CAREER_HTML,
    css=CAREER_CSS,
    js=COMPONENT_JS,
)


def mount_chat_ui(
    mode: str,
    messages: list[dict[str, str]],
    profile: dict[str, str],
    api_key_ready: bool,
    chat_status: str,
    chat_error: bool,
    profile_status: str,
    model: str,
) -> Any:
    st.html(STREAMLIT_FULLSCREEN_STYLE)
    component = CAREER_COMPONENT if mode == "career" else GENERAL_COMPONENT
    return component(
        key=f"html_chat_{mode}",
        data={
            "mode": mode,
            "messages": messages,
            "profile": profile,
            "api_key_ready": api_key_ready,
            "chat_status": chat_status,
            "chat_error": chat_error,
            "profile_status": profile_status,
            "model": model,
        },
        width="stretch",
        height="content",
        on_action_change=lambda: None,
    )
