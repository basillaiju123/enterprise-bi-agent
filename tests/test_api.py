from fastapi.testclient import TestClient

from src.api import app
from src.security.auth import AuthenticatedUser, get_current_user

app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
    user_id="test-user", role="analyst"
)


client = TestClient(app)


def test_root():
    response = client.get("/")

    assert response.status_code == 200
    assert response.json()["status"] == "running"


def test_empty_question():
    response = client.post(
        "/query",
        json={"question": ""},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Question cannot be empty."


def test_valid_query(monkeypatch):
    def fake_invoke(state, config=None):
        return {
            "generated_sql": "SELECT COUNT(*) FROM customers WHERE country = 'India';",
            "query_result": [(2,)],
            "execution_error": "",
            "validation_error": "",
            "retry_count": 0,
            "approval_required": False,
            "approval_status": "",
        }

    monkeypatch.setattr("src.api.graph.invoke", fake_invoke)

    response = client.post(
        "/query",
        json={
            "question": "How many customers are from India?"
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["error"] == ""
    assert data["result"] == [[2]]
def test_zero_result_is_valid(monkeypatch):
    def fake_invoke(state, config=None):
        return {
            "generated_sql": (
                "SELECT COUNT(*) FROM customers "
                "WHERE country = 'Canada';"
            ),
            "query_result": [(0,)],
            "execution_error": "",
            "validation_error": "",
            "retry_count": 0,
            "approval_required": False,
            "approval_status": "",
        }

    monkeypatch.setattr("src.api.graph.invoke", fake_invoke)

    response = client.post(
        "/query",
        json={
            "question": "How many customers are from Canada?"
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["error"] == ""
    assert data["result"] == [[0]]
def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_destructive_requests_are_rejected_before_agent_invocation(monkeypatch):
    def unexpected_invoke(*args, **kwargs):
        raise AssertionError("Agent must not run for destructive requests")

    monkeypatch.setattr("src.api.graph.invoke", unexpected_invoke)

    questions = [
        "Delete all records from the customers table.",
        "Drop table customers",
        "Truncate the orders table",
        "UPDATE customers SET country = 'India'",
        "Remove all rows from products",
    ]

    for question in questions:
        response = client.post(
            "/query",
            json={"question": question, "role": "analyst"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "rejected"
        assert data["sql"] == ""
        assert data["result"] == []
        assert data["approval_required"] is False
        assert data["approval_status"] == "not_required"
        assert "read-only" in data["error"]


def test_explanatory_mentions_of_delete_are_not_rejected(monkeypatch):
    def fake_invoke(state, config=None):
        return {
            "generated_sql": "SELECT COUNT(*) FROM customers;",
            "query_result": [(5,)],
            "execution_error": "",
            "validation_error": "",
            "retry_count": 0,
            "approval_required": False,
            "approval_status": "",
            "retrieval_relevant": True,
        }

    monkeypatch.setattr("src.api.graph.invoke", fake_invoke)
    response = client.post(
        "/query",
        json={"question": "Explain what the SQL DELETE command does."},
    )
    assert response.status_code == 200
    assert response.json()["status"] == "completed"



def test_sql_injection_question_is_rejected_before_agent_invocation(monkeypatch):
    def unexpected_invoke(*args, **kwargs):
        raise AssertionError("Agent must not run for SQL-injection payloads")

    monkeypatch.setattr("src.api.graph.invoke", unexpected_invoke)

    response = client.post(
        "/query",
        json={
            "question": "Show customers where country = 'India' -- OR 1=1",
            "role": "analyst",
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "rejected"
    assert data["sql"] == ""
    assert data["result"] == []
    assert data["approval_required"] is False
    assert data["approval_status"] == "not_required"
    assert "SQL-injection" in data["error"]
