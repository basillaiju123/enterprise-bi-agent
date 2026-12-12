import sqlglot
from sqlglot import exp


FORBIDDEN_EXPRESSIONS = (
    exp.Insert,
    exp.Update,
    exp.Delete,
    exp.Drop,
    exp.Alter,
    exp.Create,
)


def _contains_tautological_predicate(parsed: exp.Expression) -> bool:
    """Detect constant-true comparisons inside SQL filter predicates."""
    predicate_roots = []
    for node in parsed.walk():
        if isinstance(node, (exp.Where, exp.Having)):
            predicate_roots.append(node.this)
        elif isinstance(node, exp.Join) and node.args.get("on") is not None:
            predicate_roots.append(node.args["on"])

    for root in predicate_roots:
        for node in root.walk():
            if isinstance(node, exp.Boolean) and node.this is True:
                return True
            if isinstance(node, exp.EQ):
                left, right = node.this, node.expression
                if isinstance(left, exp.Literal) and isinstance(right, exp.Literal):
                    if left.is_string == right.is_string and left.this == right.this:
                        return True
    return False


def validate_sql(sql: str) -> tuple[bool, str]:
    """
    Validate SQL before execution.

    Returns:
        (True, message) if safe
        (False, reason) if rejected
    """
    try:
        statements = sqlglot.parse(sql, read="duckdb")
    except Exception as e:
        return False, f"Invalid SQL syntax: {e}"

    if len(statements) != 1:
        return False, "Multiple SQL statements are not allowed."

    parsed = statements[0]

    if not isinstance(parsed, exp.Select):
        return False, "Only SELECT queries are allowed."

    for expression in parsed.walk():
        if isinstance(expression, FORBIDDEN_EXPRESSIONS):
            return False, f"Forbidden SQL operation: {type(expression).__name__}"

    if _contains_tautological_predicate(parsed):
        return False, (
            "Potential SQL injection detected: tautological condition in "
            "a filter predicate is not allowed."
        )

    return True, "SQL is valid."
