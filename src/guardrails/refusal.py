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
    # Repair the common Windows-1252 decoding of UTF-8 right single quote
    # before NFKC, which otherwise expands the trademark character to "TM".
    repaired = (text or "").replace("â€™", "'")
    normalized = unicodedata.normalize("NFKC", repaired).casefold()
    tokens = tuple(re.findall(r"[a-z]+", normalized))
    return any(tokens[: len(prefix)] == prefix for prefix in _REFUSAL_PREFIXES)
