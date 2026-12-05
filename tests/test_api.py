"""Tests for grok-x-search.

No API key and no network access are needed: the HTTP call is stubbed
with a canned ``/v1/responses`` payload shaped like the real one
(message item with ``output_text`` + ``url_citation`` annotations).
Run:  python3 -m unittest discover -s tests -v
"""

import io
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from grok_x_search import api, cli  # noqa: E402

# A realistic /v1/responses body: one message with two X citations
# (one via annotation, one via an inline [[n]](url) link) and one
# non-X citation that must be ignored as a post.
FAKE_RESPONSE = {
    "id": "resp_test123",
    "model": "grok-4.7",
    "output": [
        {
            "type": "message",
            "role": "assistant",
            "content": [
                {
                    "type": "output_text",
                    "text": (
                        "People on X are excited about free VPS offers. "
                        "See [[1]](https://x.com/nmyx888/status/111) for one example."
                    ),
                    "annotations": [
                        {
                            "type": "url_citation",
                            "url": "https://x.com/nmyx888/status/111",
                            "title": "Nodaroo free VPS",
                            "start_index": 0,
                            "end_index": 10,
                        },
                        {
                            "type": "url_citation",
                            "url": "https://x.com/diwen4188/status/222",
                            "title": "My test post",
                            "start_index": 11,
                            "end_index": 20,
                        },
                        {
                            "type": "url_citation",
                            "url": "https://example.com/not-x",
                            "title": "Not an X post",
                        },
                    ],
                }
            ],
        }
    ],
    "usage": {"input_tokens": 100, "output_tokens": 50},
}


class FakeHTTPResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False


class BuildRequestTests(unittest.TestCase):
    def test_x_only_tool(self):
        req = api.build_request("free VPS")
        self.assertEqual(req["model"], "grok-4.7")
        self.assertEqual(req["tools"], [{"type": "x_search"}])
        self.assertIn("free VPS", req["input"])

    def test_handles_and_dates(self):
        req = api.build_request(
            "q",
            handles=["@SpaceX", "NASA"],
            from_date="2026-12-01",
            to_date="2026-12-05",
            limit=5,
        )
        tool = req["tools"][0]
        self.assertEqual(tool["allowed_x_handles"], ["SpaceX", "NASA"])
        self.assertEqual(tool["from_date"], "2026-12-01")
        self.assertEqual(tool["to_date"], "2026-12-05")
        self.assertIn("up to 5 posts", req["input"])

    def test_handles_and_exclude_conflict(self):
        with self.assertRaises(ValueError):
            api.build_request("q", handles=["a"], exclude=["b"])

    def test_lang_added_to_prompt(self):
        req = api.build_request("q", lang="zh-CN")
        self.assertIn("zh-CN", req["input"])


class ParseResponseTests(unittest.TestCase):
    def test_extracts_posts_and_ignores_non_x(self):
        result = api.parse_response(FAKE_RESPONSE)
        self.assertEqual(len(result["posts"]), 2)
        self.assertEqual(result["posts"][0]["handle"], "nmyx888")
        self.assertEqual(
            result["posts"][0]["url"], "https://x.com/nmyx888/status/111"
        )
        self.assertEqual(result["posts"][0]["title"], "Nodaroo free VPS")
        self.assertEqual(result["posts"][1]["handle"], "diwen4188")
        self.assertIn("free VPS", result["summary"])
        self.assertEqual(result["usage"]["input_tokens"], 100)

    def test_dedups_annotation_and_inline_link(self):
        # The nmyx888 post appears both as an annotation and as an
        # inline [[1]](url) link; it must be listed once.
        result = api.parse_response(FAKE_RESPONSE)
        urls = [p["url"] for p in result["posts"]]
        self.assertEqual(len(urls), len(set(urls)))

    def test_limit_caps_posts(self):
        result = api.parse_response(FAKE_RESPONSE, limit=1)
        self.assertEqual(len(result["posts"]), 1)

    def test_empty_output(self):
        result = api.parse_response({"output": [], "usage": {}})
        self.assertEqual(result["summary"], "")
        self.assertEqual(result["posts"], [])


class SearchTests(unittest.TestCase):
    def test_missing_api_key(self):
        with mock.patch.dict("os.environ", {}, clear=True):
            with self.assertRaises(api.GrokXSearchError) as ctx:
                api.search("q")
        self.assertIn("XAI_API_KEY", str(ctx.exception))

    def test_mocked_http_call(self):
        payload = json.dumps(FAKE_RESPONSE).encode()
        fake = FakeHTTPResponse(payload)
        with mock.patch.dict("os.environ", {"XAI_API_KEY": "test-key"}):
            with mock.patch(
                "urllib.request.urlopen", return_value=fake
            ) as urlopen:
                result = api.search("free VPS", limit=5)
        # The request carried the key and the x_search tool.
        sent = urlopen.call_args[0][0]
        self.assertEqual(sent.get_header("Authorization"), "Bearer test-key")
        body = json.loads(sent.data.decode())
        self.assertEqual(body["tools"], [{"type": "x_search"}])
        self.assertEqual(body["model"], "grok-4.7")
        self.assertEqual(len(result["posts"]), 2)


class CliTests(unittest.TestCase):
    def test_help_exits_zero(self):
        with self.assertRaises(SystemExit) as ctx:
            cli.main(["--help"])
        self.assertEqual(ctx.exception.code, 0)

    def test_missing_query_exits_two(self):
        with self.assertRaises(SystemExit) as ctx:
            cli.main([])
        self.assertEqual(ctx.exception.code, 2)

    def test_bad_limit_returns_two(self):
        self.assertEqual(cli.main(["q", "--limit", "0"]), 2)

    def test_json_output_with_mock(self):
        payload = json.dumps(FAKE_RESPONSE).encode()
        with mock.patch.dict("os.environ", {"XAI_API_KEY": "test-key"}):
            with mock.patch(
                "urllib.request.urlopen",
                return_value=FakeHTTPResponse(payload),
            ):
                out = io.StringIO()
                with mock.patch("sys.stdout", out):
                    code = cli.main(["free VPS", "--json"])
        self.assertEqual(code, 0)
        data = json.loads(out.getvalue())
        self.assertEqual(len(data["posts"]), 2)
        self.assertEqual(data["posts"][0]["handle"], "nmyx888")


if __name__ == "__main__":
    unittest.main()
