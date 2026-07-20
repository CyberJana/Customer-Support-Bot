"""
utils/helpers.py — General utility functions used across the project.
"""

import json
import os
import re
import secrets
import time
import unicodedata
from typing import Any, Dict, List, Optional

from utils.logger import get_logger

logger = get_logger(__name__)


def generate_session_token(length: int = 32) -> str:
    """Return a cryptographically secure random token for anonymous sessions."""
    return secrets.token_hex(length)


def slugify(text: str) -> str:
    """Convert *text* to a URL-safe slug."""
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    text = re.sub(r"[^\w\s-]", "", text).strip().lower()
    return re.sub(r"[-\s]+", "-", text)


def truncate_text(text: str, max_length: int = 200, suffix: str = "…") -> str:
    """Truncate *text* to *max_length* characters, appending *suffix*."""
    if len(text) <= max_length:
        return text
    return text[:max_length - len(suffix)] + suffix


def safe_json_loads(value: Optional[str], default: Any = None) -> Any:
    """Parse JSON, returning *default* on any error."""
    if not value:
        return default
    try:
        return json.loads(value)
    except (json.JSONDecodeError, TypeError):
        logger.warning(f"Could not parse JSON: {value[:100]}")
        return default


def safe_json_dumps(obj: Any, default: Any = None) -> Optional[str]:
    """Serialise *obj* to JSON, returning *default* on any error."""
    try:
        return json.dumps(obj, ensure_ascii=False)
    except (TypeError, ValueError) as exc:
        logger.warning(f"Could not serialise to JSON: {exc}")
        return default


def human_file_size(size_bytes: int) -> str:
    """Return a human-readable file size string (e.g. '1.4 MB')."""
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size_bytes < 1024:
            return f"{size_bytes:.1f} {unit}"
        size_bytes //= 1024
    return f"{size_bytes:.1f} PB"


def extract_file_extension(filename: str) -> str:
    """Return the lower-cased file extension without the leading dot."""
    _, ext = os.path.splitext(filename)
    return ext.lstrip(".").lower()


def timer() -> callable:
    """Return a callable that gives elapsed milliseconds since creation."""
    start = time.perf_counter()
    return lambda: int((time.perf_counter() - start) * 1000)


def clean_text(text: str) -> str:
    """Normalise whitespace and remove control characters."""
    text = unicodedata.normalize("NFKC", text)
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def chunk_list(lst: List[Any], size: int) -> List[List[Any]]:
    """Split *lst* into consecutive chunks of *size*."""
    return [lst[i : i + size] for i in range(0, len(lst), size)]


def build_citation_text(sources: List[Dict]) -> str:
    """Build a markdown citation block from a list of source dicts."""
    if not sources:
        return ""
    lines = ["\n\n**Sources:**"]
    for i, src in enumerate(sources, 1):
        name = src.get("filename", "Unknown")
        score = src.get("similarity_score", 0)
        lines.append(f"{i}. **{name}** (relevance: {score:.0%})")
    return "\n".join(lines)
