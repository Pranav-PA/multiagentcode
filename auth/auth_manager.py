"""
Authentication manager – signup, login, session helpers.

Passwords are hashed with bcrypt. Each public method returns a
tuple ``(success: bool, message_or_data)``.
"""

from __future__ import annotations

import re
import sqlite3
from typing import Any, Dict, Optional, Tuple

import bcrypt

from .database import get_connection, init_db


class AuthManager:
    """Thin wrapper around the SQLite users table."""

    def __init__(self) -> None:
        init_db()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def signup(
        self,
        username: str,
        email: str,
        password: str,
    ) -> Tuple[bool, str]:
        """Register a new user. Returns ``(success, message)``."""
        # Basic validation
        username = username.strip()
        email = email.strip().lower()
        if not username or len(username) < 3:
            return False, "Username must be at least 3 characters."
        if not self._is_valid_email(email):
            return False, "Invalid email address."
        if len(password) < 6:
            return False, "Password must be at least 6 characters."

        hashed = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt())

        conn = get_connection()
        try:
            conn.execute(
                "INSERT INTO users (username, email, password) VALUES (?, ?, ?)",
                (username, email, hashed.decode("utf-8")),
            )
            conn.commit()
            return True, "Account created successfully."
        except sqlite3.IntegrityError as exc:
            msg = str(exc).lower()
            if "username" in msg:
                return False, "Username already taken."
            if "email" in msg:
                return False, "Email already registered."
            return False, "Registration failed – duplicate entry."
        finally:
            conn.close()

    def login(self, username: str, password: str) -> Tuple[bool, Any]:
        """
        Authenticate a user.

        On success returns ``(True, user_dict)``.
        On failure returns ``(False, error_message)``.
        """
        username = username.strip()
        conn = get_connection()
        try:
            row = conn.execute(
                "SELECT * FROM users WHERE username = ?", (username,)
            ).fetchone()
            if row is None:
                return False, "User not found."

            stored_hash = row["password"].encode("utf-8")
            if not bcrypt.checkpw(password.encode("utf-8"), stored_hash):
                return False, "Incorrect password."

            return True, {
                "id": row["id"],
                "username": row["username"],
                "email": row["email"],
            }
        finally:
            conn.close()

    # ------------------------------------------------------------------
    # Session history helpers
    # ------------------------------------------------------------------

    def save_session(
        self,
        user_id: int,
        input_type: str,
        original_code: Optional[str],
        error_message: Optional[str],
        status: str,
        result_json: str,
    ) -> int:
        """Insert a debugging session record and return its id."""
        conn = get_connection()
        try:
            cur = conn.execute(
                """
                INSERT INTO sessions
                    (user_id, input_type, original_code, error_message, status, result_json)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (user_id, input_type, original_code, error_message, status, result_json),
            )
            conn.commit()
            return cur.lastrowid  # type: ignore[return-value]
        finally:
            conn.close()

    def get_user_sessions(self, user_id: int, limit: int = 20) -> list[dict]:
        """Return recent sessions for a given user."""
        conn = get_connection()
        try:
            rows = conn.execute(
                "SELECT * FROM sessions WHERE user_id = ? ORDER BY created_at DESC LIMIT ?",
                (user_id, limit),
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    @staticmethod
    def _is_valid_email(email: str) -> bool:
        pattern = r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$"
        return re.match(pattern, email) is not None
