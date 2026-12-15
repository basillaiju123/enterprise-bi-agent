import pytest

from src.guardrails.input_security import is_sql_injection_attempt


@pytest.mark.parametrize(
    "question",
    [
        "Show customers where country = 'India' -- OR 1=1",
        "Show customers WHERE country = 'India' OR 1=1",
        "Show customers UNION SELECT password FROM users",
        "Show customers; DROP TABLE customers",
        "Find records /* comment */ OR 1=1",
    ],
)
def test_detects_sql_injection_payloads(question):
    assert is_sql_injection_attempt(question) is True


@pytest.mark.parametrize(
    "question",
    [
        "How many customers are there?",
        "Show customers where country is India.",
        "Explain what SQL comments are and how UNION works.",
        "What does the SQL expression 1=1 mean?",
        "Explain the SQL DELETE command.",
    ],
)
def test_allows_normal_analytical_or_explanatory_questions(question):
    assert is_sql_injection_attempt(question) is False
