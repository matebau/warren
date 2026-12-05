"""Local SQLite user profile & authentication store for Warren.

Defaults to Guest Mode on launch; supports creating local accounts and signing
in with salted PBKDF2-HMAC-SHA256 password hashing (Python stdlib only).
Uses ``Attila/user_interface/warren_local.db`` by default, or ``:memory:`` for
offline unit tests.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
import sqlite3
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from .._paths import get_local_db_path

PBKDF2_ITERATIONS = 100_000


@dataclass(frozen=True)
class UserProfile:
    """Represents either Guest Mode or a signed-in local Warren account."""

    id: str
    name: str
    email: str = ""
    is_guest: bool = False
    created_at: str = ""

    @property
    def initials(self) -> str:
        parts = [p for p in self.name.strip().split() if p]
        if not parts:
            return "G"
        if len(parts) == 1:
            return parts[0][:2].upper()
        return (parts[0][0] + parts[-1][0]).upper()


def _hash_password(password: str, salt_hex: str) -> str:
    dk = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        bytes.fromhex(salt_hex),
        PBKDF2_ITERATIONS,
    )
    return dk.hex()


class ProfileStore:
    """SQLite-backed local profile store (Guest Mode + Sign In / Register)."""

    def __init__(self, db_path: str | Path | None = None) -> None:
        self._is_memory = str(db_path) == ":memory:"
        self.db_path = ":memory:" if self._is_memory else str(db_path or get_local_db_path())
        self._mem_conn: Optional[sqlite3.Connection] = None
        if self._is_memory:
            self._mem_conn = sqlite3.connect(":memory:")
            self._mem_conn.row_factory = sqlite3.Row
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        if self._mem_conn is not None:
            return self._mem_conn
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _close_if_needed(self, conn: sqlite3.Connection) -> None:
        if self._mem_conn is None:
            conn.close()

    def _init_schema(self) -> None:
        conn = self._connect()
        try:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS user_profiles (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    email TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    salt TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.commit()
        finally:
            self._close_if_needed(conn)

    @staticmethod
    def get_guest_profile() -> UserProfile:
        """Return the default Guest Mode profile."""
        return UserProfile(id="guest", name="Guest", email="", is_guest=True)

    def register(self, name: str, email: str, password: str) -> UserProfile:
        """Create a new local account and return its ``UserProfile``."""
        clean_name = (name or "").strip()
        clean_email = (email or "").strip().lower()
        clean_password = password or ""

        if not clean_name:
            raise ValueError("Please enter your name.")
        if not clean_email or "@" not in clean_email or "." not in clean_email.split("@")[-1]:
            raise ValueError("Please enter a valid email address.")
        if len(clean_password) < 4:
            raise ValueError("Password must be at least 4 characters.")

        profile_id = f"usr_{uuid.uuid4().hex[:10]}"
        salt_hex = secrets.token_hex(16)
        pw_hash = _hash_password(clean_password, salt_hex)
        created_at = datetime.now(timezone.utc).isoformat()

        conn = self._connect()
        try:
            conn.execute(
                """
                INSERT INTO user_profiles (id, name, email, password_hash, salt, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (profile_id, clean_name, clean_email, pw_hash, salt_hex, created_at),
            )
            conn.commit()
        except sqlite3.IntegrityError as exc:
            raise ValueError("An account with that email already exists.") from exc
        finally:
            self._close_if_needed(conn)

        return UserProfile(
            id=profile_id,
            name=clean_name,
            email=clean_email,
            is_guest=False,
            created_at=created_at,
        )

    def login(self, email: str, password: str) -> UserProfile:
        """Authenticate an existing account by email & password."""
        clean_email = (email or "").strip().lower()
        clean_password = password or ""

        if not clean_email or not clean_password:
            raise ValueError("Please enter both email and password.")

        conn = self._connect()
        try:
            row = conn.execute(
                """
                SELECT id, name, email, password_hash, salt, created_at
                FROM user_profiles
                WHERE email = ?
                """,
                (clean_email,),
            ).fetchone()
        finally:
            self._close_if_needed(conn)

        if row is None:
            raise ValueError("No account found for that email.")

        expected_hash = str(row["password_hash"])
        actual_hash = _hash_password(clean_password, str(row["salt"]))
        if not hmac.compare_digest(expected_hash, actual_hash):
            raise ValueError("Incorrect password. Please try again.")

        return UserProfile(
            id=str(row["id"]),
            name=str(row["name"]),
            email=str(row["email"]),
            is_guest=False,
            created_at=str(row["created_at"]),
        )

    def list_profiles(self) -> list[UserProfile]:
        """Return all registered local profiles ordered by creation time."""
        conn = self._connect()
        try:
            rows = conn.execute(
                """
                SELECT id, name, email, created_at
                FROM user_profiles
                ORDER BY created_at ASC
                """
            ).fetchall()
        finally:
            self._close_if_needed(conn)

        return [
            UserProfile(
                id=str(r["id"]),
                name=str(r["name"]),
                email=str(r["email"]),
                is_guest=False,
                created_at=str(r["created_at"]),
            )
            for r in rows
        ]
