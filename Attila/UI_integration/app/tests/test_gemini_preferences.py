"""Offline tests for Profile model selection and receipt requests."""

import os
import unittest
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import flet as ft

from gemini_models import DEFAULT_PAID_MODEL, PAID_MODELS, list_available_models
from gemini_preferences import GeminiPreferences
import gemini_models as _gm

HAS_GENAI = _gm.genai is not None
if HAS_GENAI:
    from main import GEMINI_PREFERENCES_KEY, main
    from read_receipt import Receipt
else:
    GEMINI_PREFERENCES_KEY = "gemini_model_preferences"
    main = None  # type: ignore[assignment]
    Receipt = None  # type: ignore[assignment,misc]


class TestGeminiPreferences(unittest.TestCase):
    def test_existing_install_defaults_to_automatic_free_receipts(self):
        for saved in (None, "[0]", "invalid"):
            preferences = GeminiPreferences.from_storage(saved)
            self.assertFalse(preferences.paid_mode)
            self.assertIsNone(preferences.receipt_model)

    def test_removed_model_resets_to_economical_default(self):
        preferences = GeminiPreferences.from_storage('{"paid_mode": true, "base_model": "retired"}')
        self.assertEqual(preferences.receipt_model, DEFAULT_PAID_MODEL)

    def test_catalog_lists_only_known_generation_models_returned_for_key(self):
        fake_genai = MagicMock()
        fake_types = MagicMock()
        with patch("gemini_models.genai", fake_genai), patch("gemini_models.types", fake_types):
            factory = fake_genai.Client
            models = factory.return_value.__enter__.return_value.models
            models.list.return_value = [
                SimpleNamespace(name="models/gemini-4-neon", supported_actions=["generateContent"]),
                SimpleNamespace(name="models/gemini-4-carbon", supported_actions=["countTokens"]),
                SimpleNamespace(name="models/veo-3", supported_actions=["generateContent"]),
            ]
            self.assertEqual([model.id for model in list_available_models("test-key")], ["gemini-4-neon"])
            self.assertEqual(factory.call_args.kwargs["api_key"], "test-key")


@unittest.skipIf(not HAS_GENAI, "google-genai/pydantic not installed on this desktop Python")
class TestProfileReceiptRouting(unittest.IsolatedAsyncioTestCase):
    async def test_saved_paid_default_applies_to_scans_and_free_mode_keeps_fallback(self):
        saved = {"gemini_api_key": "test-key"}

        async def set_value(key, value):
            saved[key] = value

        secure_storage = MagicMock(get=AsyncMock(side_effect=saved.get), set=AsyncMock(side_effect=set_value))
        chosen = next(model for model in PAID_MODELS if model.id == "gemini-4-neon")
        picker = MagicMock(pick_files=AsyncMock(return_value=[SimpleNamespace(name="receipt.jpg", bytes=b"photo")]))
        receipt = Receipt(merchant=None, date=None, items=[], total=None, currency=None)

        async def open_section(page, index):
            await page.drawer.on_change(SimpleNamespace(control=SimpleNamespace(selected_index=index)))
            return page.add.call_args.args[0].content.controls[0].content

        async def scan(page):
            section = await open_section(page, 1)
            upload = next(button for button in section.controls[1].controls if button.content == "Upload receipt")
            await upload.on_click(None)
            await page.views[-1].controls[0].content.controls[-1].controls[-1].on_click(None)

        def new_page():
            return MagicMock(platform=ft.PagePlatform.ANDROID, views=[ft.View()], close_drawer=AsyncMock())

        with TemporaryDirectory() as folder, patch.dict(os.environ, {"FLET_APP_STORAGE_DATA": folder}), \
                patch("main.fss.SecureStorage", return_value=secure_storage), \
                patch("main.ft.FilePicker", return_value=picker), \
                patch("main.list_available_models", return_value=(chosen,)) as catalog, \
                patch("main.read_receipt_image", return_value=receipt) as read_receipt:
            page = new_page()
            await main(page)
            await scan(page)
            self.assertIsNone(read_receipt.call_args.kwargs["model"])

            profile = await open_section(page, 0)
            paid_mode = next(control for control in profile.controls if isinstance(control, ft.Switch))
            model_button = next(control for control in profile.controls if isinstance(control, ft.ListTile))
            self.assertFalse(model_button.visible)
            paid_mode.value = True
            await paid_mode.on_change(SimpleNamespace(control=paid_mode))
            await model_button.on_click(None)
            await page.show_dialog.call_args.args[0].content.controls[0].on_click(None)
            catalog.assert_called_once_with("test-key")
            self.assertEqual(GeminiPreferences.from_storage(saved[GEMINI_PREFERENCES_KEY]).receipt_model, chosen.id)

            page = new_page()
            await main(page)
            await scan(page)
            self.assertEqual(read_receipt.call_args.kwargs["model"], chosen.id)

            profile = await open_section(page, 0)
            paid_mode = next(control for control in profile.controls if isinstance(control, ft.Switch))
            self.assertTrue(paid_mode.value)
            paid_mode.value = False
            await paid_mode.on_change(SimpleNamespace(control=paid_mode))
            await scan(page)
            self.assertIsNone(read_receipt.call_args.kwargs["model"])
            self.assertEqual(GeminiPreferences.from_storage(saved[GEMINI_PREFERENCES_KEY]).base_model, chosen.id)
