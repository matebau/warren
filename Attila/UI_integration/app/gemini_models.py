"""Gemini Developer API models compatible with Warren's generation requests."""

from dataclasses import dataclass

try:
    from google import genai
    from google.genai import types
except ImportError:
    genai = None  # type: ignore[assignment]
    types = None  # type: ignore[assignment]


FREE_CHAT_MODEL = "gemini-3.5-flash-lite"
DEFAULT_PAID_MODEL = FREE_CHAT_MODEL


@dataclass(frozen=True)
class GeminiModel:
    id: str
    label: str
    receipt: bool
    web_search: bool


# models.list reports API actions, but omits input modalities, structured output,
# and tool capabilities. Check these against https://aistudio.google.com/docs/models.
PAID_MODELS = (
    GeminiModel(FREE_CHAT_MODEL, "Gemini 3.5 Flash-Lite", receipt=True, web_search=True),
    GeminiModel("gemini-3.1-flash-lite", "Gemini 3.1 Flash-Lite", receipt=True, web_search=True),
    GeminiModel("gemini-3.6-flash", "Gemini 3.6 Flash", receipt=True, web_search=True),
    GeminiModel("gemini-3.8-flash", "Gemini 3.8 Flash", receipt=True, web_search=True),
    GeminiModel("gemini-4-hydrogen", "Gemini 4 Hydrogen", receipt=True, web_search=True),
    GeminiModel("gemini-3.1-pro-preview", "Gemini 3.1 Pro Preview", receipt=True, web_search=True),
    GeminiModel("gemini-4-neon", "Gemini 4 Neon", receipt=True, web_search=True),
    GeminiModel("gemini-4-carbon", "Gemini 4 Carbon", receipt=True, web_search=True),
)
_MODELS_BY_ID = {model.id: model for model in PAID_MODELS}


def model_label(model_id: str) -> str:
    model = _MODELS_BY_ID.get(model_id)
    return model.label if model else model_id


def supports_web_search(model_id: str) -> bool:
    model = _MODELS_BY_ID.get(model_id)
    return model is not None and model.web_search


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
    return tuple(model for model in PAID_MODELS if model.id in available_ids)
