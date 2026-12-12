"""Natural-language intent checks for read-only analytics requests."""

import re


# Focus on commands that request a data mutation. Merely asking what a SQL
# keyword means (for example, "Explain DELETE") is not treated as execution.
_DESTRUCTIVE_PATTERNS = (
    re.compile(
        r"\b(?:delete|remove|erase|wipe|purge|truncate|drop|clear)\b"
        r".{0,100}\b(?:all\s+)?(?:records?|rows?|data|table|database|"
        r"customers?|products?|orders?|order_items?)\b",
        re.IGNORECASE | re.DOTALL,
    ),
    re.compile(
        r"\b(?:delete\s+from|drop\s+table|truncate\s+(?:table\s+)?|"
        r"alter\s+table|insert\s+into)\s+\w+",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bupdate\s+\w+\s+set\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:update|modify|change|edit|overwrite)\b"
        r".{0,100}\b(?:customers?|products?|orders?|order_items?|records?|"
        r"rows?|database|table)\b"
        r".{0,100}\b(?:set|to|with|as|value|email|status|price|quantity)\b",
        re.IGNORECASE | re.DOTALL,
    ),
)


def is_destructive_request(question: str) -> bool:
    """Return True when a question asks to mutate or destroy stored data."""
    normalized = " ".join((question or "").split())
    if not normalized:
        return False
    return any(pattern.search(normalized) for pattern in _DESTRUCTIVE_PATTERNS)
