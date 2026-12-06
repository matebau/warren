"""Offline coverage for the always-on Gemini search configuration."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import flet as ft

import warren_chat
from chat_view import create_chat_view
from gemini_models import DEFAULT_CHAT_MODEL, GeminiModel, list_available_models
from warren_chat import ChatMessage, ChatReply, ChatStore, ask_gemini


class TestChatCatalog(unittest.TestCase):
    def test_api_listing_excludes_unknown_and_unsupported_models(self):
        fake_genai = MagicMock()
        with patch("gemini_models.genai", fake_genai), patch("gemini_models.types", MagicMock()):
            models = fake_genai.Client.return_value.__enter__.return_value.models
            models.list.return_value = [
                SimpleNamespace(name="models/gemini-4-neon", supported_actions=["generateContent"]),
                SimpleNamespace(name="models/gemini-4-carbon", supported_actions=["countTokens"]),
                SimpleNamespace(name="models/veo-3", supported_actions=["generateContent"]),
            ]
            self.assertEqual([model.id for model in list_available_models("test-key")], ["gemini-4-neon"])
            self.assertEqual(fake_genai.Client.call_args.kwargs["api_key"], "test-key")


@unittest.skipIf(warren_chat.genai is None, "google-genai not installed on this desktop Python")
class TestSearchRequest(unittest.TestCase):
    def test_default_search_tool_allows_ordinary_replies_without_sources(self):
        with patch("warren_chat.genai.Client") as factory:
            generate = factory.return_value.__enter__.return_value.models.generate_content
            generate.return_value = SimpleNamespace(text="Hello!", candidates=[])
            reply = ask_gemini("Hi", [], api_key="test-key", location=None)
        self.assertEqual(reply, ChatReply("Hello!"))
        self.assertEqual(generate.call_args.kwargs["model"], DEFAULT_CHAT_MODEL)
        self.assertIsNotNone(generate.call_args.kwargs["config"].tools[0].google_search)

    def test_grounded_links_and_previous_search_are_preserved(self):
        history = [
            ChatMessage(1, "user", "Find events"),
            ChatMessage(2, "model", "An old grounded answer", grounded=True),
            ChatMessage(3, "user", "I like apples."),
            ChatMessage(4, "model", "Got it."),
        ]
        metadata = SimpleNamespace(
            grounding_chunks=[SimpleNamespace(web=SimpleNamespace(uri="https://example.com/apples", title="Apples"))],
            search_entry_point=SimpleNamespace(rendered_content='<a href="https://www.google.com/search?q=apples">Apples</a>'),
        )
        with patch("warren_chat.genai.Client") as factory:
            generate = factory.return_value.__enter__.return_value.models.generate_content
            generate.return_value = SimpleNamespace(
                text="Current deals", candidates=[SimpleNamespace(grounding_metadata=metadata)]
            )
            reply = ask_gemini("Find current apple deals", history, api_key="test-key", location="Budapest")
        self.assertEqual([link.url for link in reply.sources], ["https://example.com/apples"])
        self.assertEqual([link.title for link in reply.suggestions], ["Apples"])
        request = generate.call_args.kwargs
        self.assertEqual(
            [content.parts[0].text for content in request["contents"]],
            ["Find events", "An old grounded answer", "I like apples.", "Got it.", "Find current apple deals"],
        )
        self.assertIn("could not be verified", request["config"].system_instruction)


    def test_personal_sharing_does_not_use_search_or_replay_private_turns_when_off(self):
        with TemporaryDirectory() as folder, patch("warren_chat.genai.Client") as factory:
            store = ChatStore(Path(folder) / "chat.sqlite3")
            chat_id, _, _ = store.save_turn(None, "Private question", ChatReply("Private reply"), personal=True)
            store.save_turn(chat_id, "Public question", ChatReply("Public reply"))
            history = store.messages(chat_id)
            self.assertEqual([msg.personal for msg in history], [True, True, False, False])
            generate = factory.return_value.__enter__.return_value.models.generate_content
            generate.return_value = SimpleNamespace(text="Reply", candidates=[])
            ask_gemini("Public follow-up", history, api_key="test-key", location=None)
            request = generate.call_args.kwargs
            self.assertEqual([item.parts[0].text for item in request["contents"]],
                             ["Public question", "Public reply", "Public follow-up"])
            self.assertTrue(request["config"].tools)
            ask_gemini("Private follow-up", history, api_key="test-key", location=None,
                       personal_context="Fictional analytics")
            request = generate.call_args.kwargs
            self.assertIn("Private reply", [item.parts[0].text for item in request["contents"]])
            self.assertFalse(request["config"].tools)


class TestSearchView(unittest.TestCase):
    def test_choose_model_and_continue_local_search_without_location(self):
        async def list_models():
            return (GeminiModel("gemini-no-search", "No search", False),
                    GeminiModel("gemini-4-neon", "Gemini 4 Neon", True))

        async def call_inline(function, *args, **kwargs):
            return function(*args, **kwargs)

        async def exercise(view, actions, page):
            model_item = next(item for item in actions[-1].items if item.content == "Chat model")
            await model_item.on_click(None)
            picker = page.show_dialog.call_args.args[0]
            tiles = picker.content.content.controls
            self.assertEqual([tile.title.value for tile in tiles], ["Gemini 4 Neon"])
            await tiles[0].on_click(None)

            composer, send_button = view.controls[-1].controls
            composer.value = "Find apples near me"
            await send_button.on_click(None)
            location_dialog = page.show_dialog.call_args.args[0]
            skip = location_dialog.content.content.controls[-1]
            self.assertEqual(skip.content, "Send without location")
            await skip.on_click(None)
            self.assertEqual(composer.value, "")

        with TemporaryDirectory() as folder, patch("chat_view.asyncio.to_thread", new=call_inline), \
                patch("chat_view.ask_gemini", return_value=ChatReply("Here is a reply.")) as ask:
            page = MagicMock(platform=ft.PagePlatform.WINDOWS)
            store = ChatStore(Path(folder) / "chat.sqlite3")
            view, _header, actions, _refresh = create_chat_view(
                page, store, lambda: "test-key", get_available_models=list_models
            )
            with self.assertRaises(StopIteration):
                exercise(view, actions, page).send(None)
            self.assertEqual(ask.call_args.kwargs["model"], "gemini-4-neon")
            self.assertIsNone(ask.call_args.kwargs["location"])
            self.assertTrue(store.list_chats())

    def test_personal_context_requires_explicit_opt_in(self):
        async def call_inline(function, *args, **kwargs):
            return function(*args, **kwargs)

        async def exercise(view, page):
            composer, send_button = view.controls[-1].controls
            data_button = view.controls[3].controls[0]
            composer.value = "How much did I spend?"
            await send_button.on_click(None)
            await data_button.on_click(None)
            page.show_dialog.call_args.args[0].actions[-1].on_click(None)
            composer.value = "Where did I shop?"
            await send_button.on_click(None)

        with TemporaryDirectory() as folder, patch("chat_view.asyncio.to_thread", new=call_inline), \
                patch("chat_view.ask_gemini", return_value=ChatReply("Here is a reply.")) as ask, \
                patch("chat_view.build_personal_context_for_prompt", return_value="Device records") as context:
            root = Path(folder)
            page = MagicMock(platform=ft.PagePlatform.WINDOWS)
            view, *_ = create_chat_view(page, ChatStore(root / "chat.sqlite3"), lambda: "test-key", storage_root=root)
            with self.assertRaises(StopIteration):
                exercise(view, page).send(None)
            context.assert_called_once_with(root, "Where did I shop?", include_personal_data=True, health_by_day=None)
            self.assertEqual([call.kwargs["personal_context"] for call in ask.call_args_list], ["", "Device records"])
