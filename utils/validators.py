"""
Input validation and sanitization utilities.
"""

from __future__ import annotations

import os
import re
from typing import Optional, Tuple


# Maximum code size: 100 KB
MAX_CODE_SIZE = 100_000
ALLOWED_EXTENSIONS = {".py", ".pyw"}


def validate_code_input(
    code: Optional[str] = None,
    error_message: Optional[str] = None,
) -> Tuple[bool, str]:
    """
    Validate that at least one of *code* or *error_message* is provided and
    within acceptable limits.

    Returns (is_valid, message).
    """
    code = (code or "").strip()
    error_message = (error_message or "").strip()

    if not code and not error_message:
        return False, "Please provide at least a code snippet or an error message."

    if code and len(code) > MAX_CODE_SIZE:
        return False, f"Code exceeds maximum allowed size ({MAX_CODE_SIZE:,} characters)."

    if error_message and len(error_message) > MAX_CODE_SIZE:
        return False, f"Error message exceeds maximum allowed size ({MAX_CODE_SIZE:,} characters)."

    return True, "Input is valid."


def sanitize_filename(filename: str) -> str:
    """
    Strip path separators and other dangerous characters from a filename,
    returning only the base name.
    """
    # Take only the base name
    name = os.path.basename(filename)
    # Remove anything that isn't alphanumeric, dash, underscore, or dot
    name = re.sub(r"[^\w.\-]", "_", name)
    return name


def validate_file_upload(filename: str, content: bytes) -> Tuple[bool, str]:
    """
    Validate an uploaded file:
      - Must have an allowed extension
      - Content must be decodable as UTF-8
      - Must not exceed MAX_CODE_SIZE

    Returns (is_valid, message).
    """
    _, ext = os.path.splitext(filename.lower())
    if ext not in ALLOWED_EXTENSIONS:
        return False, f"Only Python files are allowed ({', '.join(ALLOWED_EXTENSIONS)})."

    if len(content) > MAX_CODE_SIZE:
        return False, f"File exceeds maximum allowed size ({MAX_CODE_SIZE:,} bytes)."

    try:
        content.decode("utf-8")
    except UnicodeDecodeError:
        return False, "File does not appear to be valid UTF-8 text."

    return True, "File is valid."
