import io
import json
import os
import sys
import unittest
import urllib.error
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import automatio


def answers(*parts):
    """Each part is a body, a (status, body) pair or an error, and answers one call."""
    calls = []
    parts = list(parts)

    def urlopen(request, timeout):
        calls.append(request)
        part = parts.pop(0)
        if isinstance(part, Exception):
            raise part
        status, body = part if isinstance(part, tuple) else (200, part)
        data = io.BytesIO(body if isinstance(body, bytes) else json.dumps(body).encode())
        if status >= 400:
            raise urllib.error.HTTPError(request.full_url, status, "", {}, data)
        return data

    return mock.patch("urllib.request.urlopen", urlopen), calls


class AutomatioTest(unittest.TestCase):
    def test_refusal_says_what_to_do(self):
        patch, _ = answers((402, {"error": "No credits left", "remedy": {"action": "Add credits."}}))
        with patch, self.assertRaises(automatio.AutomatioError) as caught:
            automatio.call("key", "/x")
        self.assertEqual(str(caught.exception), "No credits left. Add credits.")
        self.assertFalse(caught.exception.is_passing)

    def test_answer_that_is_no_json(self):
        patch, _ = answers(b"<html>")
        with patch, self.assertRaisesRegex(automatio.AutomatioError, "could not be read"):
            automatio.call("key", "/x")

    def test_lost_start_is_sent_again_with_the_same_id(self):
        patch, calls = answers(urllib.error.URLError("offline"), {"jobId": "a"})
        with patch:
            self.assertEqual(automatio.start_task("key", "goal", "id-1")["jobId"], "a")
        self.assertEqual([json.loads(call.data)["idempotencyKey"] for call in calls], ["id-1", "id-1"])

    def test_refused_start_is_not_sent_again(self):
        patch, calls = answers((401, {"error": "Invalid API key"}))
        with patch, self.assertRaises(automatio.AutomatioError):
            automatio.start_task("key", "goal", "id-1")
        self.assertEqual(len(calls), 1)

    def test_task_is_followed_over_a_busy_server(self):
        pauses = []
        patch, _ = answers({"status": "running"}, (503, {}), (503, {}), {"status": "completed", "result": "yes"})
        with patch:
            task = automatio.wait_for_task("key", "a", pauses.append)
        self.assertEqual(automatio.result_text(task), "yes")
        self.assertEqual(pauses, [4, 8, 16])

    def test_result_text_of_every_end(self):
        for task, part in (
            ({"status": "completed", "result": " x "}, "x"),
            ({"status": "completed"}, "without a written result"),
            ({"status": "awaiting_input"}, "needs an answer"),
            ({"status": "failed"}, "failed"),
            ({"status": "completed", "result": "x", "resultWithheld": "mail"}, "does not hand"),
        ):
            self.assertIn(part, automatio.result_text(task))

    def test_search_and_page(self):
        patch, calls = answers(
            {"data": {"results": [{"title": "A", "url": "https://a.example"}]}},
            {"data": {"title": "A", "content": "Text"}},
            {"_storedFull": {}},
        )
        with patch:
            self.assertEqual(automatio.search("key", "ü desk")[0]["title"], "A")
            self.assertEqual(automatio.read_page("key", "https://a.example"), "# A\n\nhttps://a.example\n\nText")
            with self.assertRaisesRegex(automatio.AutomatioError, "too long"):
                automatio.read_page("key", "https://a.example")
        self.assertEqual(json.loads(calls[0].data), {"query": "ü desk"})

    def test_web_address(self):
        self.assertEqual(automatio.web_address(" example.com/a "), "https://example.com/a")
        self.assertEqual(automatio.web_address("http://example.com"), "http://example.com")
        for typed in ("", "two words.com", "localhost", "ftp://example.com", "http://[bad", "me@example.com", "1.", "etc..."):
            self.assertIsNone(automatio.web_address(typed), typed)


if __name__ == "__main__":
    unittest.main()
