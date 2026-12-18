import io
import json
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from openrouter_client import OpenRouterError, get_chat_completion


class OpenRouterClientTests(unittest.TestCase):
    @patch("openrouter_client.urlopen")
    def test_sends_chat_request_and_returns_answer(self, urlopen_mock):
        response = urlopen_mock.return_value.__enter__.return_value
        response.read.return_value = json.dumps(
            {"choices": [{"message": {"content": "안녕하세요."}}]}
        ).encode("utf-8")

        answer = get_chat_completion(
            "test-key",
            "openrouter/free",
            [{"role": "user", "content": "안녕"}],
        )

        request = urlopen_mock.call_args.args[0]
        self.assertEqual(answer, "안녕하세요.")
        self.assertEqual(request.get_header("Authorization"), "Bearer test-key")
        title = request.get_header("X-title")
        self.assertEqual(title, "Student Counseling Chatbot")
        title.encode("latin-1")
        self.assertEqual(
            json.loads(request.data),
            {
                "model": "openrouter/free",
                "messages": [{"role": "user", "content": "안녕"}],
                "stream": False,
            },
        )

    @patch("openrouter_client.urlopen")
    def test_reports_api_error_without_hiding_http_status(self, urlopen_mock):
        urlopen_mock.side_effect = HTTPError(
            "https://openrouter.ai/api/v1/chat/completions",
            401,
            "Unauthorized",
            {},
            io.BytesIO(b'{"error":{"message":"Invalid API key"}}'),
        )

        with self.assertRaisesRegex(
            OpenRouterError, "HTTP 401.*Invalid API key"
        ):
            get_chat_completion(
                "test-key", "openrouter/free", [{"role": "user", "content": "안녕"}]
            )

    def test_rejects_missing_api_key(self):
        with self.assertRaisesRegex(OpenRouterError, "API 키"):
            get_chat_completion("", "openrouter/free", [])


if __name__ == "__main__":
    unittest.main()
