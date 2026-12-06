"""Offline regression tests for the conversation sent to Gemini."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

import flet as ft
from google.genai import types

from chat_view import create_chat_view
from warren_chat import ChatMessage, ChatReply, ChatStore, Link, ask_gemini


class TestChatHistory(unittest.TestCase):
    def request_contents(self, prompt, history):
        response = types.GenerateContentResponse(
            candidates=[types.Candidate(
                content=types.Content(role="model", parts=[types.Part(text="A price comparison")]),
                grounding_metadata=types.GroundingMetadata(
                    grounding_chunks=[types.GroundingChunk(web=types.GroundingChunkWeb(
                        uri="https://example.com/product", title="Product page",
                    ))],
                ),
            )],
        )
        with patch("warren_chat.genai.Client") as factory:
            generate = factory.return_value.__enter__.return_value.models.generate_content
            generate.return_value = response
            ask_gemini(prompt, history, api_key="test-key", search=True, location="Budapest")
        return [
            (content.role, [part.text for part in content.parts])
            for content in generate.call_args.kwargs["contents"]
        ]

    def test_new_search_skips_previous_grounded_exchange(self):
        previous = [
            ChatMessage(1, "user", "Find public events with free food"),
            ChatMessage(2, "model", "Free-food event results", grounded=True),
        ]
        prompt = "Find a cheaper alternative to Lay's salted chips"
        self.assertEqual(self.request_contents(prompt, previous), [("user", [prompt])])

    def test_complete_unsearched_turn_is_kept_after_an_expired_reply(self):
        previous = [
            ChatMessage(1, "user", "Find public events with free food"),
            ChatMessage(3, "user", "What is a unit price?"),
            ChatMessage(4, "model", "The price per unit of measure."),
        ]
        self.assertEqual(self.request_contents("Compare by weight", previous), [
            ("user", ["What is a unit price?"]),
            ("model", ["The price per unit of measure."]),
            ("user", ["Compare by weight"]),
        ])


class TestChatView(unittest.IsolatedAsyncioTestCase):
    async def test_starter_search_formats_reply_and_keeps_links_distinct(self):
        with TemporaryDirectory() as folder:
            page = Mock(platform=ft.PagePlatform.ANDROID)
            store = ChatStore(Path(folder) / "chat.sqlite3")
            view, _, _ = create_chat_view(page, store, lambda: "test-key")
            thread, _, tools, billing, input_row = view.controls
            search, location, presets = tools.controls
            composer, send = input_row.controls

            free_food = next(item for item in presets.items if item.content == "Find free food")
            await free_food.on_click(None)
            self.assertTrue(search.value and location.visible and billing.visible)
            self.assertIn("free food", composer.value)
            await send.on_click(None)
            dialog = page.show_dialog.call_args.args[0]
            dialog.content.controls[0].value = "Budapest"
            await dialog.actions[-1].on_click(None)

            answer = ChatReply(
                "### Results\n\n- **Event**",
                (Link("Event page", "https://example.com/event"),),
                (Link("free food events Budapest", "https://www.google.com/search?q=events"),),
            )
            with patch("chat_view.ask_gemini", return_value=answer) as ask:
                await send.on_click(None)
                self.assertEqual(ask.call_args.kwargs["location"], "Budapest")

            self.assertFalse(billing.visible)
            self.assertIsInstance(thread.controls[0].content.controls[1], ft.Text)
            _, body, source_label, sources, suggestion_label, suggestions = thread.controls[1].content.controls
            self.assertIsInstance(body, ft.Markdown)
            self.assertEqual(body.value, answer.text)
            self.assertEqual(source_label.value, "Sources")
            self.assertEqual(sources.controls[0].url, answer.sources[0].url)
            self.assertEqual(suggestion_label.value, "Google Search suggestions")
            self.assertEqual(suggestions.controls[0].url, answer.suggestions[0].url)


if __name__ == "__main__":
    unittest.main()
