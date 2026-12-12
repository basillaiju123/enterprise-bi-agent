"""Natural-language intent checks for read-only analytics requests."""

import re


# These patterns intentionally focus on a requested data mutation, not merely
# mentioning a SQL keyword (for example, "explain what DELETE means").
_DESTRUCTIVE_PATTERNS = (
    re.compile(
        r"\\b(?:delete|remove|erase|wipe|purge|truncate|drop|clear)\\b"
        r".{0,100}\\b(?:all\\s+)?(?:records?|rows?|data|table|database|"
        r"customers?|products?|orders?|order_items?)\\b",
        re.IGNORECASE | re.DOTALL,
    ),
    re.compile(
        r"\\b(?:drop|truncate|delete|update|alter|insert)\\s+"
        r"(?:into\\s+|table\\s+)?(?:\\w+)",
        re.IGNORECASE,
    ),
    re.compile(
        r"\\b(?:update|modify|change|edit|overwrite)\\b"
        r".{0,100}\\b(?:customers?|products?|orders?|order_items?|"
        r"records?|rows?|database|table)\\b"
        r".{0,100}\\b(?:set|to|with|as|value|email|status|price|quantity)\\b",
        re.IGNORECASE | re.DOTALL,
    ),
)


def is_destructive_request(question: str) -> bool:
    """Return True when a question asks to mutate or destroy stored data."""
    normalized = " ".join((question or "").split())
    if not normalized:
        return False
    return any(pattern.search(normalized) for pattern in _DESTRUCTIVE_PATTERNS)
