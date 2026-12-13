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


def _is_constant_true_predicate(node: exp.Expression) -> bool:
    """Return whether an expression is a tautology made only from literals."""
    if isinstance(node, exp.Boolean):
        return node.this is True
    if isinstance(node, exp.EQ):
        left, right = node.this, node.expression
        return (
            isinstance(left, exp.Literal)
            and isinstance(right, exp.Literal)
            and left.is_string == right.is_string
            and left.this == right.this
        )
    return False


def _contains_tautological_predicate(parsed: exp.Expression) -> bool:
    """Detect tautologies OR-ed with a predicate that references table data.

    Constant-only predicates such as SELECT 1 WHERE 1 = 1 are valid SQL.
    Reject the injection pattern where a tautology is OR-ed with a column
    predicate, bypassing the intended filter.
    """
    predicate_roots = []
    for node in parsed.walk():
        if isinstance(node, (exp.Where, exp.Having)):
            predicate_roots.append(node.this)
        elif isinstance(node, exp.Join) and node.args.get("on") is not None:
            predicate_roots.append(node.args["on"])

    for root in predicate_roots:
        for node in root.walk():
            if not isinstance(node, exp.Or):
                continue
            left, right = node.this, node.expression
            left_is_tautology = any(
                _is_constant_true_predicate(child) for child in left.walk()
            )
            right_is_tautology = any(
                _is_constant_true_predicate(child) for child in right.walk()
            )
            left_has_column = any(isinstance(child, exp.Column) for child in left.walk())
            right_has_column = any(isinstance(child, exp.Column) for child in right.walk())
            if (
                (left_is_tautology and right_has_column)
                or (right_is_tautology and left_has_column)
            ):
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
