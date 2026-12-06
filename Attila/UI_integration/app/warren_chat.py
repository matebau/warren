"""Gemini chat and local conversation history."""

import sqlite3
import time
from collections.abc import Iterator
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
from textwrap import shorten
from urllib.parse import urlsplit

try:
    from google import genai
    from google.genai import errors, types
except ImportError:
    genai = None  # type: ignore[assignment]
    errors = None  # type: ignore[assignment]
    types = None  # type: ignore[assignment]

from gemini_models import DEFAULT_CHAT_MODEL
from llm_analytics.chat_bridge import build_augmented_instruction
try:
    from read_receipt import REQUEST_ERRORS, REQUEST_TIMEOUT_MS
except ImportError:
    REQUEST_ERRORS = (OSError,)  # type: ignore[assignment]
    REQUEST_TIMEOUT_MS = 60_000


STARTER_PROMPTS = (
    (
        "Find deals",
        "Find current deals near me for [shopping list]. Include stores, prices and dates.",
    ),
    (
        "Compare prices",
        "What's cheaper than [product] near me? Compare unit prices.",
    ),
    (
        "Find free food",
        "Which public events near me have free food this weekend? Where and when, and do I need to register or pay to enter?",
    ),
    (
        "Analyze my habits",
        "What are three things my spending, calendar and health data show about the [time period]?",
    ),
)
SEARCH_HISTORY_SECONDS = 730 * 24 * 60 * 60


@dataclass(frozen=True)
class ChatMessage:
    id: int
    role: str
    text: str
    grounded: bool = False
    personal: bool = False


@dataclass(frozen=True)
class Link:
    title: str
    url: str


@dataclass(frozen=True)
class ChatReply:
    text: str
    sources: tuple[Link, ...] = ()
    suggestions: tuple[Link, ...] = ()


class ChatError(RuntimeError):
    """A chat request could not produce a usable answer."""


def chat_title(prompt: str) -> str:
    title = " ".join(prompt.split())
    folded = title.casefold()
    if folded.startswith(("what are three things my spending", "analyze my habits over")):
        return "Habit analysis"
    if folded.startswith(("find deals near me for", "find current deals near me for")):
        return "Nearby deals"
    if folded.startswith(("which public events near me have free food", "find public events near me this weekend")):
        return "Free food nearby"
    compact = shorten(title, width=34, placeholder="…")
    if compact == "…":
        return f"{title[:33]}…"
    return compact or "Warren Chat"


class ChatStore:
    def __init__(self, path: Path):
        self.path = path

    @contextmanager
    def _database(self) -> Iterator[sqlite3.Connection]:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("PRAGMA foreign_keys = ON")
            db.execute("BEGIN IMMEDIATE")
            db.execute("""
                CREATE TABLE IF NOT EXISTS chats (
                    id INTEGER PRIMARY KEY,
                    title TEXT NOT NULL
                )
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    chat_id INTEGER NOT NULL REFERENCES chats(id),
                    role TEXT NOT NULL CHECK (role IN ('user', 'model')),
                    text TEXT NOT NULL,
                    grounded INTEGER NOT NULL DEFAULT 0,
                    personal INTEGER NOT NULL DEFAULT 0,
                    created_at INTEGER NOT NULL
                )
            """)
            if "personal" not in {row[1] for row in db.execute("PRAGMA table_info(messages)")}:
                db.execute("ALTER TABLE messages ADD COLUMN personal INTEGER NOT NULL DEFAULT 0")
            db.execute("CREATE INDEX IF NOT EXISTS messages_by_chat ON messages(chat_id, id)")
            # Search-grounded text is retained for viewing chat history only.
            db.execute(
                "DELETE FROM messages WHERE grounded = 1 AND created_at <= ?",
                (int(time.time()) - SEARCH_HISTORY_SECONDS,),
            )
            yield db

    def list_chats(self) -> list[tuple[int, str]]:
        with self._database() as db:
            return db.execute("""
                SELECT chats.id, chats.title FROM chats
                JOIN messages ON messages.chat_id = chats.id
                GROUP BY chats.id ORDER BY max(messages.id) DESC
            """).fetchall()

    def messages(self, chat_id: int) -> list[ChatMessage]:
        with self._database() as db:
            rows = db.execute(
                "SELECT id, role, text, grounded, personal FROM messages WHERE chat_id = ? ORDER BY id",
                (chat_id,),
            ).fetchall()
        return [ChatMessage(mid, role, text, bool(grounded), bool(personal))
                for mid, role, text, grounded, personal in rows]

    def save_turn(
        self, chat_id: int | None, prompt: str, reply: ChatReply, *, personal: bool = False
    ) -> tuple[int, ChatMessage, ChatMessage]:
        created_at = int(time.time())
        grounded = bool(reply.sources or reply.suggestions)
        with self._database() as db:
            if chat_id is None:
                chat_id = db.execute("INSERT INTO chats(title) VALUES (?)", (chat_title(prompt),)).lastrowid
            insert = "INSERT INTO messages(chat_id, role, text, grounded, personal, created_at) VALUES (?, ?, ?, ?, ?, ?)"
            user_id = db.execute(insert, (chat_id, "user", prompt, False, personal, created_at)).lastrowid
            reply_id = db.execute(insert, (chat_id, "model", reply.text, grounded, personal, created_at)).lastrowid
        return chat_id, ChatMessage(user_id, "user", prompt, personal=personal), ChatMessage(
            reply_id, "model", reply.text, grounded, personal,
        )


def _web_url(url: str) -> bool:
    try:
        parsed = urlsplit(url)
        return parsed.scheme in {"http", "https"} and bool(parsed.hostname) and parsed.username is None
    except ValueError:
        return False


class _SearchSuggestions(HTMLParser):
    """Extract the linked Google search suggestions supplied with an answer."""

    def __init__(self):
        super().__init__()
        self.links: list[Link] = []
        self.url = ""
        self.label: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.url = dict(attrs).get("href") or ""
            self.label.clear()

    def handle_data(self, data):
        if self.url:
            self.label.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self.url:
            label = "".join(self.label).strip()
            if label and _web_url(self.url):
                self.links.append(Link(label, self.url))
            self.url = ""


def _read_reply(response: types.GenerateContentResponse) -> ChatReply:
    text = (response.text or "").strip()
    if not text:
        raise ChatError("Gemini returned an empty reply.")
    metadata = response.candidates[0].grounding_metadata if response.candidates else None
    if metadata is None:
        return ChatReply(text)

    sources: dict[str, Link] = {}
    for chunk in metadata.grounding_chunks or []:
        if chunk.web and chunk.web.uri and _web_url(chunk.web.uri):
            sources.setdefault(chunk.web.uri, Link(chunk.web.title or chunk.web.uri, chunk.web.uri))

    suggestions = _SearchSuggestions()
    if metadata.search_entry_point and metadata.search_entry_point.rendered_content:
        suggestions.feed(metadata.search_entry_point.rendered_content)
        suggestions.close()
    return ChatReply(text, tuple(sources.values()), tuple(suggestions.links[:5]))


def ask_gemini(
    prompt: str,
    history: list[ChatMessage],
    *,
    api_key: str,
    location: str | None,
    model: str = DEFAULT_CHAT_MODEL,
    personal_context: str = "",
) -> ChatReply:
    instruction = (
        "You are Warren's shopping and local events assistant. Reply concisely in the user's language. "
        "Answer the latest user request. Use earlier turns only when relevant to that request. "
        "Search the web for current prices, offers, or events and cite your sources. "
        "If no source verifies current information, clearly say it could not be verified and avoid unverified details. "
        "For comparisons use like-for-like units and include currency. "
        "For free food, require the event listing to mention it explicitly and flag any conditions. "
        f"Today's date on the user's device is {datetime.now().astimezone().date().isoformat()}."
    )
    if location:
        instruction += f" The user supplied this location for the search: {location}."
    personal = bool(personal_context.strip())
    if personal:
        instruction = build_augmented_instruction(
            "Answer the latest request using the data supplied for this conversation. "
            "If the data is missing, say so.",
            personal_context,
        )
    else:
        history = [message for message in history if not message.personal]
    contents: list[types.Content] = []
    recent = history[-24:]
    idx = 0
    while idx + 1 < len(recent):
        user_message, reply = recent[idx], recent[idx + 1]
        if user_message.role == "user" and reply.role == "model":
            # Keep full exchanges (including grounded replies) so follow-ups remember prior insights.
            contents.extend([
                types.Content(role="user", parts=[types.Part.from_text(text=user_message.text)]),
                types.Content(role="model", parts=[types.Part.from_text(text=reply.text)]),
            ])
            idx += 2
        else:
            idx += 1
    contents.append(types.Content(role="user", parts=[types.Part.from_text(text=prompt)]))

    config = types.GenerateContentConfig(
        system_instruction=instruction,
        tools=[] if personal else [types.Tool(google_search=types.GoogleSearch())],
        automatic_continuation=False,
    )
    http_options = types.HttpOptions(
        timeout=REQUEST_TIMEOUT_MS, retry_options=types.HttpRetryOptions(attempts=1),
    )
    try:
        with genai.Client(api_key=api_key, vertexai=False, http_options=http_options) as client:
            response = client.models.generate_content(model=model, contents=contents, config=config)
    except errors.APIError as exc:
        if exc.code in (401, 403):
            message = "Gemini denied access. Check your API key and project settings in Profile."
        elif exc.code == 404:
            message = "This model is unavailable for your Gemini project. Choose another model."
        elif exc.code == 429:
            message = "Gemini quota is unavailable. Check your project's billing and search quota, or try another model."
        elif exc.code >= 500 or exc.code == 408:
            message = "Gemini is temporarily unavailable. Try again shortly."
        else:
            message = f"Gemini could not complete the request (HTTP {exc.code})."
        raise ChatError(message) from exc
    except REQUEST_ERRORS as exc:
        raise ChatError("Could not reach Gemini. Check your connection and try again.") from exc
    return _read_reply(response)
