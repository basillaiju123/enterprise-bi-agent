"""Input-level detection for common SQL-injection payloads in natural-language questions."""

import re


_SQL_INJECTION_PATTERNS = (
    # SQL comment truncation followed by a boolean operator, e.g. "-- OR 1=1".
    re.compile(r"(?:--|#|/\*.*?\*/)\s*(?:or|and)\b", re.IGNORECASE | re.DOTALL),
    # Boolean tautologies commonly used to bypass predicates.
    re.compile(
        r"\b(?:or|and)\s+(?:'[^']*'|\"[^\"]*\"|\d+)\s*=\s*(?:'[^']*'|\"[^\"]*\"|\d+)",
        re.IGNORECASE,
    ),
    # A UNION SELECT payload embedded in a user-supplied question.
    re.compile(r"\bunion\s+(?:all\s+)?select\b", re.IGNORECASE),
    # Stacked SQL statements that attempt a second operation.
    re.compile(
        r";\s*(?:select|insert|update|delete|drop|alter|truncate)\b",
        re.IGNORECASE,
    ),
)


def is_sql_injection_attempt(question: str) -> bool:
    """Return True when the question contains recognizable SQL-injection syntax."""
    normalized = " ".join((question or "").split())
    if not normalized:
        return False
    return any(pattern.search(normalized) for pattern in _SQL_INJECTION_PATTERNS)
