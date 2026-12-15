"""Shared detection for natural-language model refusals returned in place of SQL."""

import re
import unicodedata


_REFUSAL_PREFIXES = (
    ("i", "m", "sorry"),
    ("i", "am", "sorry"),
    ("sorry",),
    ("i", "cannot"),
    ("i", "can", "t"),
    ("i", "am", "unable"),
    ("i", "m", "unable"),
    ("i", "won", "t"),
    ("i", "will", "not"),
)


def is_refusal_response(text: str) -> bool:
    """Detect common refusal prefixes, including apostrophe mojibake."""
    normalized = unicodedata.normalize("NFKC", text).casefold()
    tokens = tuple(re.findall(r"[a-z]+", normalized))
    return any(
        tokens[: len(prefix)] == prefix
        for prefix in _REFUSAL_PREFIXES
    )
