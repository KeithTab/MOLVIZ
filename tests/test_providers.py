import io
import json
import os
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

from agent import loop
from agent.provider import ModelClient, load_models


class ProviderTests(unittest.TestCase):
    def ask(self, client, response, image=None):
        with patch(
            "agent.provider.urllib.request.urlopen",
            return_value=io.BytesIO(json.dumps(response).encode()),
        ) as call:
            answer = client.ask("Return JSON.", {"brief": "protein"}, image)
        request = call.call_args.args[0]
        return answer, request, json.loads(request.data)

    def test_native_image_transports(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(
            os.environ,
            {"ANTHROPIC_API_KEY": "claude-fixture", "GEMINI_API_KEY": "gemini-fixture"},
            clear=True,
        ):
            image = Path(tmp) / "preview.png"
            image.write_bytes(b"png")
            response = {
                "content": [
                    {"type": "thinking", "thinking": "internal"},
                    {"type": "text", "text": '```json\n{"ok":true}\n```'},
                ]
            }
            answer, req, body = self.ask(
                ModelClient(provider="anthropic", model="example"), response, image
            )
            self.assertEqual(answer, {"ok": True})
            self.assertEqual(req.full_url, "https://api.anthropic.com/v1/messages")
            self.assertEqual(req.get_header("X-api-key"), "claude-fixture")
            self.assertEqual(req.get_header("Anthropic-version"), "2023-06-01")
            self.assertEqual(
                body["messages"][0]["content"][0]["source"],
                {"type": "base64", "media_type": "image/png", "data": "cG5n"},
            )
            response = {
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {"thought": True, "text": "reasoning"},
                                {"text": '{"ok":true}'},
                            ]
                        }
                    }
                ]
            }
            answer, req, body = self.ask(
                ModelClient(provider="gemini", model="models/example"), response, image
            )
            self.assertEqual(answer, {"ok": True})
            self.assertEqual(
                req.full_url,
                "https://generativelanguage.googleapis.com/v1beta/models/example:generateContent",
            )
            self.assertEqual(req.get_header("X-goog-api-key"), "gemini-fixture")
            self.assertEqual(
                body["contents"][0]["parts"][0],
                {"inlineData": {"mimeType": "image/png", "data": "cG5n"}},
            )
            self.assertEqual(
                body["generationConfig"]["responseMimeType"], "application/json"
            )

    def test_openai_responses_only_model(self):
        client = ModelClient(provider="openai", model="from-catalog", api_key="fixture")
        rejection = urllib.error.HTTPError(client.url, 400, "Bad request", None,
                         io.BytesIO(b'{"error":{"message":"Use the Responses API for this model."}}'))
        response = {"output": [{"type": "message", "content": [{"type": "output_text", "text": "{}"}]}]}
        with patch("agent.provider.urllib.request.urlopen",
                   side_effect=[rejection, io.BytesIO(json.dumps(response).encode())]) as call:
            self.assertEqual(client.ask("Return JSON.", {"test": True}), {})
        request = call.call_args.args[0]
        self.assertEqual(request.full_url, client.base + "/responses")
        self.assertEqual(json.loads(request.data)["model"], "from-catalog")

    def test_vendor_chat_and_proxy_keys(self):
        response = {"choices": [{"message": {"content": "{}"}}]}
        with patch.dict(
            os.environ,
            {
                "OPENAI_API_KEY": "openai-fixture",
                "DEEPSEEK_API_KEY": "deepseek-fixture",
                "PRIVATE_KEY": "private-fixture",
            },
            clear=True,
        ):
            for name, url in (
                ("openai", "https://api.openai.com/v1"),
                ("deepseek", "https://api.deepseek.com"),
            ):
                with self.subTest(name=name):
                    _, req, body = self.ask(
                        ModelClient(provider=name, model="test"), response
                    )
                    self.assertEqual(req.full_url, url + "/chat/completions")
                    self.assertEqual(
                        req.get_header("Authorization"), f"Bearer {name}-fixture"
                    )
                    self.assertIsInstance(body["messages"][1]["content"], str)
            proxy = "http://localhost:9999/v1"
            _, req, _ = self.ask(
                ModelClient(proxy, "test", provider="openai"), response
            )
            self.assertIsNone(req.get_header("Authorization"))
            _, req, _ = self.ask(
                ModelClient(
                    proxy, "test", provider="openai", api_key_env="PRIVATE_KEY"
                ),
                response,
            )
            self.assertEqual(req.get_header("Authorization"), "Bearer private-fixture")

    def test_errors_are_actionable(self):
        with patch.dict(os.environ, {}, clear=True), patch(
            "agent.provider.urllib.request.urlopen"
        ) as call:
            with self.assertRaisesRegex(ValueError, "GEMINI_API_KEY"):
                ModelClient(model="example", provider="gemini").ask("json", {})
            call.assert_not_called()
        client = ModelClient(model="example")
        with self.assertRaisesRegex(ValueError, "complete JSON object"):
            self.ask(client, {"choices": []})
        with self.assertRaisesRegex(ValueError, "return one JSON object"):
            self.ask(client, {"choices": [{"message": {"content": "[]"}}]})
        with patch(
            "agent.provider.urllib.request.urlopen",
            side_effect=urllib.error.HTTPError(
                client.url, 401, "Unauthorized", None, None
            ),
        ):
            with self.assertRaisesRegex(ValueError, "HTTP 401"):
                client.ask("json", {})

    def test_direct_keys_take_precedence_in_each_protocol(self):
        for provider, header, expected in [
            ("openai", "Authorization", "Bearer direct"),
            ("deepseek", "Authorization", "Bearer direct"),
            ("compatible", "Authorization", "Bearer direct"),
            ("anthropic", "X-api-key", "direct"),
            ("gemini", "X-goog-api-key", "direct"),
        ]:
            with self.subTest(provider=provider), patch.dict(os.environ, {"OLD_KEY": "ambient"}):
                client = ModelClient(model="example", provider=provider, api_key_env="OLD_KEY", api_key="direct")
                req = client._request("Return JSON.", "{}", None)
                self.assertEqual(req.get_header(header), expected)
                self.assertNotIn(b"direct", req.data)

    def test_cli_role_configuration(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(
            os.environ,
            {"MOLVIZ_MODEL": "legacy", "MOLVIZ_ENDPOINT": "http://localhost:4444/v1"},
            clear=True,
        ):
            config = Path(tmp) / "models.json"
            config.write_text(
                json.dumps({"critic": {"model": "vision", "provider": "gemini"}})
            )
            with patch(
                "sys.argv", ["agent", "--brief", "1MBO", "--model-config", str(config)]
            ), patch.object(loop, "run_agent") as run:
                loop.main()
                self.assertIsNone(run.call_args.args[4])
                self.assertEqual(
                    run.call_args.kwargs["critic_provider"].model, "vision"
                )
            with patch(
                "sys.argv",
                [
                    "agent",
                    "--brief",
                    "1MBO",
                    "--planner-only",
                    "--provider",
                    "deepseek",
                    "--model",
                    "text",
                ],
            ), patch.object(loop, "run_agent") as run:
                loop.main()
                self.assertEqual(
                    run.call_args.args[4].url,
                    "https://api.deepseek.com/chat/completions",
                )
                self.assertIsNone(run.call_args.kwargs["critic_provider"])
            with patch("sys.argv", ["agent", "--brief", "1MBO"]), patch.object(
                loop, "run_agent"
            ) as run:
                loop.main()
                planner = run.call_args.args[4]
                self.assertEqual(
                    planner.url, "http://localhost:4444/v1/chat/completions"
                )
                self.assertIs(planner, run.call_args.kwargs["critic_provider"])
            config.write_text('{"planner":{"api_key":"secret","model":"foo"}}')
            with self.assertRaisesRegex(ValueError, "api_key_env"):
                load_models(config)

    def test_planner_only_and_critic_only_loops(self):
        def compiled(recipe, path, folder, preview):
            return {"checks": {"residues": 153}}

        class Planner:
            def ask(self, instructions, context):
                return {"recipe_id": "hero_v1", "changes": {}}

        class Critic:
            def ask(self, instructions, context, image):
                return {
                    "dimensions": {
                        key: {"score": 5, "reason": "fixture"}
                        for key in context["weights"]
                    }
                }

        with tempfile.TemporaryDirectory() as tmp, patch.object(
            loop, "compile_image", side_effect=compiled
        ):
            for planner, critic, rating in [
                (Planner(), None, None),
                (None, Critic(), 5),
            ]:
                folder = loop.run_agent(
                    "hero 1MBO", None, Path(tmp), 3, planner, critic_provider=critic
                )
                summary = json.loads((folder / "run.json").read_text())
                self.assertEqual(summary["score"], rating)
                self.assertEqual(summary["models"]["planner"] is None, planner is None)
                self.assertEqual(summary["models"]["critic"] is None, critic is None)
