# 학생 진로 상담 챗봇

`index.html`의 일반 AI 대화 화면과 `main.html`의 진로 상담 화면을 그대로 사용하고,
Streamlit/OpenRouter로 대화 처리를 수행합니다. 기본 모델은 OpenRouter 무료 모델 라우터인
`openrouter/free`입니다. 사용 가능한 무료 모델과 이용 제한은 바뀔 수 있습니다.

## 로컬 실행

Python 3.10 이상에서 의존성을 설치하고 OpenRouter API 키를 설정합니다.

```powershell
python -m pip install -r requirements.txt
$env:OPENROUTER_API_KEY = "발급한_OpenRouter_API_키"
streamlit run streamlit_app.py
```

필요한 경우 모델 이름은 `OPENROUTER_MODEL` 환경 변수로 바꿀 수 있습니다.

## Streamlit Community Cloud 배포

1. 코드를 GitHub 저장소에 올립니다. 학생 식별정보나 상담 기록이 들어 있는
   `student_records.json`, `student_profile.json`, `counsel_history.json`,
   `ai_chat_history.json`은 저장소에 올리지 마세요. `.gitignore`에 등록되어 있습니다.
2. Streamlit Community Cloud에서 저장소와 브랜치를 선택하고 앱 파일 경로를
   `streamlit_app.py`로 지정합니다.
3. 앱의 **Settings → Secrets**에 다음 TOML을 등록하고 저장합니다.

   ```toml
   OPENROUTER_API_KEY = "발급한_OpenRouter_API_키"
   OPENROUTER_MODEL = "openrouter/free"
   ```

4. 앱을 배포합니다. API 키는 소스 코드나 GitHub에 저장하지 말고 Secrets에만 보관하세요.

## 개인정보 및 기록 안내

- 진로 상담 모드에서는 사용자가 입력한 프로필이 대화와 함께 OpenRouter 및 선택된
  모델 제공자에게 전송됩니다. 일반 대화 모드에서는 프로필을 전송하지 않습니다.
- 학번과 이름은 조회하거나 저장하지 않습니다. 기존 HTML의 프로필은 현재 세션에만
  저장되며, 학생별 영구 기록은 사용하지 않습니다.
- 실명, 학번, 연락처, 건강 정보 등 식별 가능하거나 민감한 정보는 입력하지 마세요.
- 프로필과 대화는 Streamlit 서버 메모리에 현재 접속 세션 동안만 보관되며 앱 서버 파일이나
  영구 데이터베이스에는 저장되지 않습니다. 세션이 종료되거나 앱이 재시작되면 사라집니다.
  필요한 대화는 앱의 다운로드 기능으로 직접 저장할 수 있습니다.
- OpenRouter와 모델 제공자의 데이터 처리 및 보관 조건을 확인한 뒤 사용하세요.

## 테스트

```powershell
python -m unittest -v
```

`index.html`과 `main.html`은 화면 템플릿으로 사용됩니다. 앱은
`streamlit_app.py`에서 시작하고 화면과 Streamlit 간 연결은 `html_chat_ui.py`가 담당합니다.
`counsel_server.py`는 이전 Ollama 프로그램의 파일이며 Streamlit Cloud에서는 실행하지 않습니다.
