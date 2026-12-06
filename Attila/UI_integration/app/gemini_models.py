"""Gemini Developer API models compatible with Warren's generation requests."""

from dataclasses import dataclass

try:
    from google import genai
    from google.genai import types
except ImportError:
    genai = None  # type: ignore[assignment]
    types = None  # type: ignore[assignment]


DEFAULT_CHAT_MODEL = "gemini-3.5-flash-lite"


@dataclass(frozen=True)
class GeminiModel:
    id: str
    label: str
    web_search: bool


# models.list reports API actions but omits tool capabilities.
# Check search support against https://aistudio.google.com/docs/models.
CHAT_MODELS = (
    GeminiModel(DEFAULT_CHAT_MODEL, "Gemini 3.5 Flash-Lite", web_search=True),
    GeminiModel("gemini-3.1-flash-lite", "Gemini 3.1 Flash-Lite", web_search=True),
    GeminiModel("gemini-3.6-flash", "Gemini 3.6 Flash", web_search=True),
    GeminiModel("gemini-3.8-flash", "Gemini 3.8 Flash", web_search=True),
    GeminiModel("gemini-4-hydrogen", "Gemini 4 Hydrogen", web_search=True),
    GeminiModel("gemini-3.1-pro-preview", "Gemini 3.1 Pro Preview", web_search=True),
    GeminiModel("gemini-4-neon", "Gemini 4 Neon", web_search=True),
    GeminiModel("gemini-4-carbon", "Gemini 4 Carbon", web_search=True),
)
_MODELS_BY_ID = {model.id: model for model in CHAT_MODELS}


def model_label(model_id: str) -> str:
    model = _MODELS_BY_ID.get(model_id)
    return model.label if model else model_id


def list_available_models(api_key: str) -> tuple[GeminiModel, ...]:
    """List compatible model IDs advertised by Google for the configured API key."""
    http_options = types.HttpOptions(
        timeout=12_000,
        retry_options=types.HttpRetryOptions(attempts=1),
    )
    with genai.Client(api_key=api_key, vertexai=False, http_options=http_options) as client:
        available_ids = {
            model.name.removeprefix("models/")
            for model in client.models.list()
            if model.name and "generateContent" in (model.supported_actions or ())
        }
    return tuple(model for model in CHAT_MODELS if model.id in available_ids)
