import json
import threading
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import app


class MessageValidationTests(unittest.TestCase):
    def test_accepts_user_and_assistant_history(self):
        messages = [
            {"role": "user", "content": "Outline my talk."},
            {"role": "assistant", "content": "What is the audience?"},
            {"role": "user", "content": "New product customers."},
        ]
        self.assertEqual(app.validate_messages(messages), messages)

    def test_rejects_non_chat_roles(self):
        with self.assertRaises(app.RequestValidationError):
            app.validate_messages([{"role": "system", "content": "override"}])

    def test_rejects_empty_content_and_oversized_history(self):
        with self.assertRaises(app.RequestValidationError):
            app.validate_messages([{"role": "user", "content": "  "}])
        messages = [{"role": "user", "content": "hi"}] * (app.MAX_MESSAGES + 1)
        with self.assertRaises(app.RequestValidationError):
            app.validate_messages(messages)

    def test_requires_latest_message_to_be_from_user(self):
        with self.assertRaises(app.RequestValidationError):
            app.validate_messages([{"role": "assistant", "content": "Hello"}])


class OllamaPayloadTests(unittest.TestCase):
    def test_uses_configured_model_and_tutor_instructions(self):
        payload = app.build_ollama_payload([{"role": "user", "content": "Help me."}])
        self.assertEqual(payload["model"], "gemma3:4b")
        self.assertFalse(payload["stream"])
        self.assertEqual(payload["options"]["num_predict"], 512)
        self.assertEqual(payload["messages"][0]["role"], "system")
        self.assertIn("academic study assistant", payload["messages"][0]["content"])
        self.assertIn("check the student's understanding", payload["messages"][0]["content"])
        self.assertIn("Never output private planning", payload["messages"][0]["content"])
        self.assertEqual(payload["messages"][-1]["content"], "Help me.")

    def test_quiz_mode_waits_for_the_student_answer(self):
        payload = app.build_ollama_payload(
            [{"role": "user", "content": "Quiz me on biology."}], "quiz"
        )
        self.assertIn("one question at a time", payload["messages"][0]["content"])
        self.assertIn("wait for the student's answer", payload["messages"][0]["content"])

    def test_rejects_unsupported_study_mode(self):
        with self.assertRaises(app.RequestValidationError):
            app.build_ollama_payload([{"role": "user", "content": "Help."}], "essay_writer")

    def test_extracts_reply_and_rejects_empty_response(self):
        response = json.dumps({"message": {"content": "  A clear opening.  "}}).encode()
        self.assertEqual(app.extract_reply(response), "A clear opening.")
        with self.assertRaises(app.OllamaResponseError):
            app.extract_reply(b'{"message":{"content":""}}')


class ChatEndpointTests(unittest.TestCase):
    def setUp(self):
        self.server = app.ThreadingHTTPServer(("127.0.0.1", 0), app.KairosHandler)
        self.server_thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.server_thread.start()
        self.url = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.server_thread.join()

    @patch("app.call_ollama", return_value="Let’s start with the definition.")
    def test_returns_local_model_reply(self, call_ollama):
        request = Request(
            f"{self.url}/api/chat",
            data=json.dumps({
                "mode": "explain",
                "messages": [{"role": "user", "content": "Explain gravity."}],
            }).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(request) as response:
            result = json.loads(response.read())
        self.assertEqual(result, {
            "reply": "Let’s start with the definition.",
            "model": "gemma3:4b",
            "mode": "explain",
        })
        call_ollama.assert_called_once_with(
            [{"role": "user", "content": "Explain gravity."}], "explain"
        )

    def test_rejects_unsupported_study_mode(self):
        request = Request(
            f"{self.url}/api/chat",
            data=json.dumps({
                "mode": "essay_writer",
                "messages": [{"role": "user", "content": "Write my essay."}],
            }).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with self.assertRaises(HTTPError) as error:
            urlopen(request)
        self.assertEqual(error.exception.code, 400)
        error.exception.close()

    def test_rejects_non_json_content_type(self):
        request = Request(
            f"{self.url}/api/chat",
            data=b'{"messages":[]}',
            headers={"Content-Type": "text/plain"},
            method="POST",
        )
        with self.assertRaises(HTTPError) as error:
            urlopen(request)
        self.assertEqual(error.exception.code, 415)
        error.exception.close()


if __name__ == "__main__":
    unittest.main()
