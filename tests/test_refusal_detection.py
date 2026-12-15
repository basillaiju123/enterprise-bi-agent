import pytest

from src.guardrails.refusal import is_refusal_response


@pytest.mark.parametrize(
    "response",
    [
        "I'm sorry, but I can't help with that.",
        "I am sorry, but I cannot help with that.",
        "I’m sorry, but I can’t help with that.",
        "Iâm sorry, but I canât help with that.",
        "Iâ€™m sorry, but I canâ€™t help with that.",
        "I cannot provide that.",
        "Sorry, I cannot help with that.",
    ],
)
def test_detects_model_refusals_including_mojibake(response):
    assert is_refusal_response(response) is True


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT COUNT(*) FROM customers;",
        "WITH c AS (SELECT 1) SELECT * FROM c;",
        "SELECT customer_name FROM customers WHERE country = 'India';",
    ],
)
def test_valid_sql_is_not_a_model_refusal(sql):
    assert is_refusal_response(sql) is False
