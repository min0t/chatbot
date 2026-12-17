from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from urllib.parse import unquote
from urllib.request import Request, urlopen


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STUDENT_RECORDS_FILE = "student_records.json"


def read_json(filename, default):
    path = os.path.join(BASE_DIR, filename)
    if not os.path.exists(path):
        write_json(filename, default)
    with open(path, "r", encoding="utf-8") as file:
        return json.load(file)


def write_json(filename, data):
    path = os.path.join(BASE_DIR, filename)
    with open(path, "w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)


def valid_student_id(student_id):
    return isinstance(student_id, str) and 0 < len(student_id.strip()) <= 64


def read_student_records():
    records = read_json(STUDENT_RECORDS_FILE, {})
    if not isinstance(records, dict):
        raise ValueError("Student records must be a JSON object")
    return records


class CounselHandler(BaseHTTPRequestHandler):
    def send_json(self, status, data):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def read_body(self):
        length = int(self.headers.get("Content-Length", "0"))
        if length < 0:
            raise ValueError("Invalid Content-Length")
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        career_paths = ("/counsel", "/main.html", "/counsel_bot.html")
        if path in ("/", "/ai-chat") + career_paths:
            filename = "main.html" if path in career_paths else "index.html"
            try:
                with open(os.path.join(BASE_DIR, filename), "rb") as file:
                    body = file.read()
            except OSError:
                self.send_error(404, "%s not found" % filename)
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif path == "/api/profile":
            try:
                self.send_json(200, read_json("student_profile.json", {}))
            except (OSError, ValueError):
                self.send_json(500, {"error": "Could not read student profile"})
        elif path == "/api/history":
            try:
                self.send_json(200, read_json("counsel_history.json", []))
            except (OSError, ValueError):
                self.send_json(500, {"error": "Could not read counseling history"})
        elif path == "/api/ai-history":
            try:
                history = read_json("ai_chat_history.json", [])
                if not isinstance(history, list):
                    raise ValueError("AI chat history must be a JSON list")
                self.send_json(200, history)
            except (OSError, ValueError):
                self.send_json(500, {"error": "Could not read AI chat history"})
        else:
            self.send_json(404, {"error": "Not found"})

    def do_POST(self):
        path = self.path.split("?", 1)[0]
        try:
            data = self.read_body()
        except (ValueError, UnicodeDecodeError):
            self.send_json(400, {"error": "Request body must be valid JSON"})
            return

        if path == "/api/ai-chat":
            question = data.get("question") if isinstance(data, dict) else None
            if not isinstance(question, str) or not question.strip():
                self.send_json(400, {"error": "A non-empty question is required"})
                return
            question = question.strip()
            try:
                history = read_json("ai_chat_history.json", [])
                if not isinstance(history, list):
                    raise ValueError("AI chat history must be a JSON list")
                messages = []
                for entry in history[-20:]:
                    if not isinstance(entry, dict) or not isinstance(entry.get("question"), str) or not isinstance(entry.get("answer"), str):
                        raise ValueError("Invalid AI chat history entry")
                    messages.append({"role": "user", "content": entry["question"]})
                    messages.append({"role": "assistant", "content": entry["answer"]})
                messages.append({"role": "user", "content": question})
                request = Request(
                    "http://localhost:11434/api/chat",
                    data=json.dumps({
                        "model": "qwen3.5:4b",
                        "messages": messages,
                        "stream": False,
                    }).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                )
                with urlopen(request, timeout=180) as response:
                    result = json.loads(response.read().decode("utf-8"))
                answer = result["message"]["content"]
                history.append({
                    "time": self.date_time_string(),
                    "question": question,
                    "answer": answer,
                })
                write_json("ai_chat_history.json", history)
                self.send_json(200, {"answer": answer})
            except (OSError, ValueError, KeyError, TypeError):
                self.send_json(502, {"error": "Could not get or save the AI response"})
        elif path == "/api/student/lookup":
            student_id = data.get("student_id") if isinstance(data, dict) else None
            name = data.get("name", "") if isinstance(data, dict) else ""
            profile = data.get("profile", {}) if isinstance(data, dict) else {}
            if not valid_student_id(student_id) or not isinstance(name, str) or not isinstance(profile, dict):
                self.send_json(400, {"error": "A valid student ID, name, and profile are required"})
                return
            student_id = student_id.strip()
            try:
                records = read_student_records()
                record = records.get(student_id)
                exists = record is not None
                if not exists:
                    if not name.strip():
                        self.send_json(400, {"error": "A name is required for a new student"})
                        return
                    record = {"name": name.strip(), "profile": profile, "history": []}
                    records[student_id] = record
                    write_json(STUDENT_RECORDS_FILE, records)
                if not isinstance(record, dict):
                    raise ValueError("Student record must be a JSON object")
                saved_profile = record.get("profile", {})
                history = record.get("history", [])
                if not isinstance(saved_profile, dict) or not isinstance(history, list):
                    raise ValueError("Invalid student profile or counseling history")
                self.send_json(200, {
                    "exists": exists,
                    "student_id": student_id,
                    "name": record.get("name", name.strip()),
                    "profile": saved_profile,
                    "history": history,
                })
            except (OSError, ValueError):
                self.send_json(500, {"error": "Could not load or save student record"})
        elif path == "/api/profile":
            if isinstance(data, dict) and "student_id" in data:
                student_id = data.get("student_id")
                profile = data.get("profile")
                name = data.get("name")
                if not valid_student_id(student_id) or not isinstance(profile, dict):
                    self.send_json(400, {"error": "A valid student ID and profile are required"})
                    return
                student_id = student_id.strip()
                try:
                    records = read_student_records()
                    record = records.get(student_id)
                    if not isinstance(record, dict):
                        self.send_json(404, {"error": "Student record not found"})
                        return
                    record["profile"] = profile
                    if isinstance(name, str) and name.strip():
                        record["name"] = name.strip()
                    records[student_id] = record
                    write_json(STUDENT_RECORDS_FILE, records)
                    self.send_json(200, {"ok": True})
                except (OSError, ValueError):
                    self.send_json(500, {"error": "Could not save student profile"})
            else:
                try:
                    write_json("student_profile.json", data)
                    self.send_json(200, {"ok": True})
                except OSError:
                    self.send_json(500, {"error": "Could not save student profile"})
        elif path == "/api/counsel":
            question = data.get("question") if isinstance(data, dict) else None
            if not isinstance(question, str) or not question.strip():
                self.send_json(400, {"error": "A non-empty question is required"})
                return
            student_id = data.get("student_id") if isinstance(data, dict) else None
            records = None
            record = None
            if student_id is not None:
                if not valid_student_id(student_id):
                    self.send_json(400, {"error": "A valid student ID is required"})
                    return
                student_id = student_id.strip()
                try:
                    records = read_student_records()
                    record = records.get(student_id)
                except (OSError, ValueError):
                    self.send_json(500, {"error": "Could not load student record"})
                    return
                if not isinstance(record, dict):
                    self.send_json(404, {"error": "Student record not found"})
                    return
                profile = record.get("profile", {})
                if not isinstance(profile, dict):
                    self.send_json(500, {"error": "Invalid student profile"})
                    return
            else:
                try:
                    profile = read_json("student_profile.json", {})
                except (OSError, ValueError):
                    self.send_json(500, {"error": "Could not read student profile"})
                    return
            try:
                prompt = (
                    "학생 프로필을 참고해 질문에 답해주세요.\n"
                    f"학생 프로필: {json.dumps(profile, ensure_ascii=False)}\n"
                    f"질문: {question}"
                )
                request = Request(
                    "http://localhost:11434/api/chat",
                    data=json.dumps({
                        "model": "qwen3.5:4b",
                        "messages": [{"role": "user", "content": prompt}],
                        "stream": False,
                    }).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                )
                with urlopen(request, timeout=180) as response:
                    result = json.loads(response.read().decode("utf-8"))
                answer = result["message"]["content"]
                if student_id is not None:
                    history = record.get("history", [])
                    if not isinstance(history, list):
                        raise ValueError("Counseling history must be a JSON list")
                    history.append({
                        "time": self.date_time_string(),
                        "question": question,
                        "answer": answer,
                    })
                    record["history"] = history
                    records[student_id] = record
                    write_json(STUDENT_RECORDS_FILE, records)
                else:
                    history = read_json("counsel_history.json", [])
                    if not isinstance(history, list):
                        raise ValueError("Counseling history must be a JSON list")
                    history.append({
                        "time": self.date_time_string(),
                        "question": question,
                        "answer": answer,
                    })
                    write_json("counsel_history.json", history)
                self.send_json(200, {"answer": answer})
            except (OSError, ValueError, KeyError, TypeError):
                self.send_json(502, {"error": "Could not get or save the Ollama response"})
        else:
            self.send_json(404, {"error": "Not found"})

    def do_DELETE(self):
        path = self.path.split("?", 1)[0]
        if path == "/api/ai-history":
            try:
                write_json("ai_chat_history.json", [])
                self.send_json(200, {"ok": True})
            except OSError:
                self.send_json(500, {"error": "Could not clear AI chat history"})
            return
        prefix = "/api/students/"
        suffix = "/history"
        if path.startswith(prefix) and path.endswith(suffix):
            encoded_id = path[len(prefix):-len(suffix)]
            if not encoded_id or "/" in encoded_id:
                self.send_json(404, {"error": "Not found"})
                return
            student_id = unquote(encoded_id)
            if not valid_student_id(student_id):
                self.send_json(400, {"error": "A valid student ID is required"})
                return
            try:
                records = read_student_records()
                record = records.get(student_id.strip())
                if not isinstance(record, dict):
                    self.send_json(404, {"error": "Student record not found"})
                    return
                record["history"] = []
                records[student_id.strip()] = record
                write_json(STUDENT_RECORDS_FILE, records)
                self.send_json(200, {"ok": True})
            except (OSError, ValueError):
                self.send_json(500, {"error": "Could not clear student counseling history"})
        elif path == "/api/history":
            try:
                write_json("counsel_history.json", [])
                self.send_json(200, {"ok": True})
            except OSError:
                self.send_json(500, {"error": "Could not clear counseling history"})
        else:
            self.send_json(404, {"error": "Not found"})


if __name__ == "__main__":
    print("Counsel server running at http://localhost:8000")
    ThreadingHTTPServer(("0.0.0.0", 8000), CounselHandler).serve_forever()