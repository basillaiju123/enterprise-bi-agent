from src.security.sql_authorizer import authorize_sql
from src.execution_node import execute_sql_node


def test_viewer_can_access_allowed_table():
    allowed, message = authorize_sql(
        "SELECT * FROM customers;",
        "viewer",
    )

    assert allowed is True
    assert message == "SQL is authorized."


def test_viewer_cannot_access_orders():
    allowed, message = authorize_sql(
        "SELECT * FROM orders;",
        "viewer",
    )

    assert allowed is False
    assert "orders" in message


def test_viewer_cannot_access_restricted_join():
    allowed, message = authorize_sql(
        """
        SELECT *
        FROM orders
        JOIN customers
            ON orders.customer_id = customers.customer_id;
        """,
        "viewer",
    )

    assert allowed is False
    assert "orders" in message


def test_admin_can_access_orders():
    allowed, message = authorize_sql(
        "SELECT * FROM orders;",
        "admin",
    )

    assert allowed is True
    assert message == "SQL is authorized."


def test_execution_blocks_unauthorized_query():
    state = {
        "user_question": "Show me orders",
        "user_role": "viewer",
        "schema_context": "",
        "generated_sql": "SELECT * FROM orders;",
        "validation_error": "",
        "authorization_error": "",
        "execution_error": "",
        "query_result": [],
        "retry_count": 0,
        "expected_result": [],
        "evaluation_mode": False,
    }

    result = execute_sql_node(state)

    assert result["authorization_error"] != ""
    assert "not authorized" in result["authorization_error"]
    assert result["query_result"] == []

def test_validation_rejects_viewer_orders_before_hitl():
    from src.validation_node import validate_sql_node
    from src.graph_routing import route_after_validation

    state = {
        "user_question": "Show me all orders",
        "user_role": "viewer",
        "generated_sql": "SELECT * FROM orders ORDER BY order_id;",
        "validation_error": "",
        "authorization_error": "",
        "execution_error": "",
        "query_result": [],
        "approval_required": False,
        "approval_status": "",
        "generation_refusal": False,
        "refusal_message": "",
    }

    result = validate_sql_node(state)

    assert "not authorized" in result["authorization_error"]
    assert result["approval_required"] is False
    assert result["approval_status"] == "not_required"
    assert route_after_validation(result) == "reject"


def test_validation_allows_viewer_customers_before_hitl():
    from src.validation_node import validate_sql_node
    from src.graph_routing import route_after_validation

    state = {
        "user_question": "Show customers",
        "user_role": "viewer",
        "generated_sql": "SELECT * FROM customers;",
        "validation_error": "",
        "authorization_error": "",
        "execution_error": "",
        "query_result": [],
        "approval_required": False,
        "approval_status": "",
        "generation_refusal": False,
        "refusal_message": "",
    }

    result = validate_sql_node(state)

    assert result["authorization_error"] == ""
    assert route_after_validation(result) == "approve"



def test_execution_connection_is_opened_read_only(monkeypatch):
    import src.execution_node as execution

    calls = []
    class FakeCursor:
        description = [("customer_name",)]
        def fetchall(self):
            return [("Alice",)]

    class FakeConnection:
        def execute(self, sql):
            return FakeCursor()
        def close(self):
            pass

    def fake_connect(path, read_only=False):
        calls.append((path, read_only))
        return FakeConnection()

    monkeypatch.setattr(execution.duckdb, "connect", fake_connect)
    state = {
        "user_question": "Show customers",
        "user_role": "analyst",
        "generated_sql": "SELECT customer_name FROM customers;",
        "validation_error": "",
        "authorization_error": "",
        "execution_error": "",
        "query_result": [],
        "retry_count": 0,
        "expected_result": [],
        "evaluation_mode": False,
    }
    result = execution.execute_sql_node(state)
    assert result["query_result"] == [("Alice",)]
    assert calls == [(execution.DB_PATH, True)]
