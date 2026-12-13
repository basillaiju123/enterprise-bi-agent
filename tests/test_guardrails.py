from src.guardrails.validator import validate_sql


def test_valid_select():
    sql = "SELECT * FROM customers;"
    is_valid, message = validate_sql(sql)

    assert is_valid is True


def test_delete_is_rejected():
    sql = "DELETE FROM customers;"
    is_valid, message = validate_sql(sql)

    assert is_valid is False


def test_drop_is_rejected():
    sql = "DROP TABLE customers;"
    is_valid, message = validate_sql(sql)

    assert is_valid is False


def test_multiple_statements_are_rejected():
    sql = "SELECT * FROM customers; SELECT * FROM orders;"
    is_valid, message = validate_sql(sql)

    assert is_valid is False

def test_tautological_numeric_predicate_is_rejected():
    is_valid, message = validate_sql(
        "SELECT * FROM customers WHERE country = 'India' OR 1 = 1;"
    )
    assert is_valid is False
    assert "Potential SQL injection detected" in message


def test_tautological_string_predicate_is_rejected():
    is_valid, message = validate_sql(
        "SELECT * FROM customers WHERE country = 'India' OR 'x' = 'x';"
    )
    assert is_valid is False
    assert "Potential SQL injection detected" in message


def test_legitimate_or_filter_is_allowed():
    is_valid, message = validate_sql(
        "SELECT * FROM customers WHERE country = 'India' OR country = 'Canada';"
    )
    assert is_valid is True


def test_constant_projection_is_not_mistaken_for_injection():
    is_valid, message = validate_sql(
        "SELECT 1 = 1 AS is_true FROM customers;"
    )
    assert is_valid is True


def test_line_comment_cannot_add_an_or_predicate():
    is_valid, message = validate_sql(
        "SELECT * FROM customers WHERE country = 'India' -- OR 1=1"
    )
    assert is_valid is True
    assert message == "SQL is valid."


def test_block_comment_cannot_add_an_or_predicate():
    is_valid, message = validate_sql(
        "SELECT * FROM customers WHERE country = 'India' /* OR 1=1 */"
    )
    assert is_valid is True
    assert message == "SQL is valid."


def test_tautology_after_block_comment_is_rejected():
    is_valid, message = validate_sql(
        "SELECT * FROM customers "
        "WHERE country = 'India' /* comment */ OR 1=1;"
    )
    assert is_valid is False
    assert "Potential SQL injection detected" in message


def test_second_statement_after_line_comment_is_rejected():
    is_valid, message = validate_sql(
        "SELECT * FROM customers; -- harmless-looking comment\\n"
        "DROP TABLE customers;"
    )
    assert is_valid is False
    assert "Multiple SQL statements" in message


def test_second_statement_after_block_comment_is_rejected():
    is_valid, message = validate_sql(
        "SELECT * FROM customers; /* comment */ DROP TABLE customers;"
    )
    assert is_valid is False
    assert "Multiple SQL statements" in message
