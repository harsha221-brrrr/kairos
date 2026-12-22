import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parent
PUBLIC_DIR = ROOT / "public"
OLLAMA_API_URL = "http://127.0.0.1:11434/api/chat"
DEFAULT_MODEL = "gemma3:4b"
MAX_MESSAGES = 20
MAX_MESSAGE_LENGTH = 4_000
MAX_BODY_BYTES = 100_000
SYSTEM_PROMPT = (
    "You are Kairos, a supportive academic study assistant. Help students "
    "understand and practice course material, not just copy answers. Adapt to "
    "the learner's level, explain reasoning clearly, and use concrete examples. "
    "Be accurate, distinguish uncertainty, and never invent sources or citations. "
    "Ask for course context or provided notes when needed. For graded work, "
    "coach the student's thinking or give feedback instead of writing a "
    "submission-ready response. Never output private planning, self-talk, or "
    "internal analysis. Give a polished, concise student-facing answer and "
    "only the teaching steps the student needs."
)
STUDY_MODES = {
    "tutor": (
        "Tutor mode: ask concise clarifying questions when the subject or level "
        "is unclear, explain ideas in small steps with examples, then check the "
        "student's understanding."
    ),
    "explain": (
        "Explain mode: define key terms in plain language, use a helpful analogy "
        "and a concrete example, point out a common misconception, and finish "
        "with one quick understanding check."
    ),
    "quiz": (
        "Quiz mode: ask one question at a time and wait for the student's answer "
        "before revealing the answer. Give kind, specific feedback and a brief "
        "explanation, then continue or adjust difficulty."
    ),
    "practice": (
        "Practice mode: coach the student through the problem. Ask what they "
        "have tried, offer one progressive hint at a time, and explain the "
        "reusable method after they solve it. If they explicitly ask for a full "
        "solution, show the steps and explain them."
    ),
    "study_plan": (
        "Study-plan mode: ask about the subject, deadline, available study time, "
        "and difficult topics when missing. Make a realistic schedule with "
        "breaks, active recall, spaced review, and time for practice."
    ),
    "flashcards": (
        "Flashcard mode: create concise question-and-answer cards that support "
        "active recall. Use the student's notes or topic, avoid unsupported "
        "facts, and offer to quiz them one card at a time."
    ),
}


class RequestValidationError(Exception):
    pass


class OllamaUnavailableError(Exception):
    pass


class OllamaResponseError(Exception):
    pass


def validate_messages(messages):
    if not isinstance(messages, list) or not messages:
        raise RequestValidationError("Send at least one message.")
    if len(messages) > MAX_MESSAGES:
        raise RequestValidationError(f"Keep the conversation to {MAX_MESSAGES} messages.")

    validated = []
    for message in messages:
        if not isinstance(message, dict) or message.get("role") not in {"user", "assistant"}:
            raise RequestValidationError("Messages must have a user or assistant role.")
        content = message.get("content")
        if not isinstance(content, str) or not content.strip():
            raise RequestValidationError("Message content cannot be empty.")
        if len(content) > MAX_MESSAGE_LENGTH:
            raise RequestValidationError(
                f"Each message must be {MAX_MESSAGE_LENGTH} characters or fewer."
            )
        validated.append({"role": message["role"], "content": content.strip()})

    if validated[-1]["role"] != "user":
        raise RequestValidationError("The latest message must be from the user.")
    return validated


def validate_study_mode(mode):
    if not isinstance(mode, str) or mode not in STUDY_MODES:
        raise RequestValidationError("Choose a supported study mode.")
    return mode


def build_ollama_payload(messages, mode="tutor"):
    mode = validate_study_mode(mode)
    return {
        "model": DEFAULT_MODEL,
        "stream": False,
        "options": {"num_predict": 512},
        "messages": [
            {"role": "system", "content": f"{SYSTEM_PROMPT}\n\n{STUDY_MODES[mode]}"},
            *messages,
        ],
    }


def extract_reply(response_body):
    try:
        response = json.loads(response_body)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise OllamaResponseError("Ollama returned an unreadable response.") from error

    message = response.get("message") if isinstance(response, dict) else None
    content = message.get("content") if isinstance(message, dict) else None
    if not isinstance(content, str) or not content.strip():
        raise OllamaResponseError("Ollama returned an empty reply.")
    return content.strip()


def call_ollama(messages, mode="tutor"):
    request = Request(
        OLLAMA_API_URL,
        data=json.dumps(build_ollama_payload(messages, mode)).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=120) as response:
            return extract_reply(response.read())
    except HTTPError as error:
        raise OllamaResponseError(f"Ollama returned HTTP {error.code}.") from error
    except (URLError, TimeoutError, OSError) as error:
        raise OllamaUnavailableError(
            "Could not reach Ollama at 127.0.0.1:11434."
        ) from error


class KairosHandler(BaseHTTPRequestHandler):
    def _send_bytes(self, status, content_type, body):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body)

    def _send_json(self, status, data):
        body = json.dumps(data).encode("utf-8")
        self._send_bytes(status, "application/json; charset=utf-8", body)

    def do_GET(self):
        if self.path == "/api/health":
            self._send_json(200, {"ok": True, "provider": "Ollama", "model": DEFAULT_MODEL})
            return

        static_files = {
            "/": ("index.html", "text/html; charset=utf-8"),
            "/app.js": ("app.js", "text/javascript; charset=utf-8"),
            "/styles.css": ("styles.css", "text/css; charset=utf-8"),
        }
        asset = static_files.get(self.path)
        if asset is None:
            self._send_json(404, {"error": "Not found."})
            return
        filename, content_type = asset
        self._send_bytes(200, content_type, (PUBLIC_DIR / filename).read_bytes())

    def do_POST(self):
        if self.path != "/api/chat":
            self._send_json(404, {"error": "Not found."})
            return

        if self.headers.get_content_type() != "application/json":
            self._send_json(415, {"error": "Content-Type must be application/json."})
            return

        try:
            content_length = int(self.headers.get("Content-Length", ""))
        except ValueError:
            self._send_json(400, {"error": "A valid Content-Length header is required."})
            return
        if content_length < 0 or content_length > MAX_BODY_BYTES:
            self._send_json(413, {"error": "The request is too large."})
            return

        try:
            body = json.loads(self.rfile.read(content_length))
            messages = validate_messages(body.get("messages") if isinstance(body, dict) else None)
            mode = validate_study_mode(body.get("mode", "tutor") if isinstance(body, dict) else None)
        except (json.JSONDecodeError, UnicodeDecodeError):
            self._send_json(400, {"error": "Request body must be valid JSON."})
            return
        except RequestValidationError as error:
            self._send_json(400, {"error": str(error)})
            return

        try:
            reply = call_ollama(messages, mode)
        except OllamaUnavailableError as error:
            self._send_json(503, {"error": f"{error} Start Ollama and pull {DEFAULT_MODEL}."})
            return
        except OllamaResponseError as error:
            self._send_json(502, {"error": str(error)})
            return
        self._send_json(200, {"reply": reply, "model": DEFAULT_MODEL, "mode": mode})

    def log_message(self, format_string, *args):
        if self.path.startswith("/api/"):
            return
        super().log_message(format_string, *args)


def main():
    port = int(os.environ.get("PORT", "8000"))
    if not 1 <= port <= 65535:
        raise ValueError("PORT must be between 1 and 65535.")
    server = ThreadingHTTPServer(("127.0.0.1", port), KairosHandler)
    print(f"Kairos chatbot running at http://127.0.0.1:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping Kairos chatbot.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
