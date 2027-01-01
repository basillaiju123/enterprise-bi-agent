import os
import sqlite3
from uuid import uuid4

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from langgraph.types import Command

from src.graph import graph
from src.security.auth import AuthenticatedUser, get_current_user
from src.graph_routing import get_query_status
from src.guardrails.intent import is_destructive_request
from src.guardrails.input_security import is_sql_injection_attempt


app = FastAPI(
    title="Enterprise BI Agent",
    description="Agentic Text-to-SQL and Business Analytics API",
    version="1.0.0",
)

# Restrict browser access to explicitly configured frontend origins.
# Set FRONTEND_ORIGINS to a comma-separated list for preview/custom domains.
_frontend_origins = [
    origin.strip()
    for origin in os.getenv(
        "FRONTEND_ORIGINS",
        "https://enterprise-bi-agent.vercel.app",
    ).split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_frontend_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)



_THREAD_OWNERS_DB = os.getenv("THREAD_OWNERS_DB", "data/thread_owners.sqlite")


def _init_thread_owners() -> None:
    with sqlite3.connect(_THREAD_OWNERS_DB) as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS thread_owners (
                thread_id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )


def _register_thread_owner(thread_id: str, user_id: str) -> None:
    _init_thread_owners()
    with sqlite3.connect(_THREAD_OWNERS_DB) as connection:
        connection.execute(
            "INSERT INTO thread_owners (thread_id, user_id) VALUES (?, ?)",
            (thread_id, user_id),
        )


def _user_owns_thread(thread_id: str, user_id: str) -> bool:
    _init_thread_owners()
    with sqlite3.connect(_THREAD_OWNERS_DB) as connection:
        row = connection.execute(
            "SELECT 1 FROM thread_owners WHERE thread_id = ? AND user_id = ?",
            (thread_id, user_id),
        ).fetchone()
    return row is not None


# ---------------------------------------------------------
# Request / Response Models
# ---------------------------------------------------------

class QueryRequest(BaseModel):
    question: str


class QueryResponse(BaseModel):
    question: str
    status: str
    sql: str
    result: list
    error: str
    retries: int
    cache_hit: bool
    thread_id: str
    approval_required: bool
    approval_status: str


class ApprovalRequest(BaseModel):
    approved: bool

def _public_query_sql(result: dict) -> str:
    """Do not disclose generated SQL when authorization rejects a request."""
    if result.get("authorization_error"):
        return ""
    return result.get("generated_sql", "")


def _approval_is_required(status: str, required: bool) -> bool:
    """A terminal approval decision no longer requires user action."""
    return required and status not in ("approved", "rejected")


def _public_query_error(result: dict) -> str:
    """Return stable UTF-8-safe messages for refusal and authorization states."""
    if result.get("generation_refusal"):
        return "The model declined to generate SQL for this request."
    return (
        result.get("authorization_error", "")
        or result.get("execution_error", "")
        or result.get("validation_error", "")
        or result.get("retrieval_error", "")
        or result.get("refusal_message", "")
    )



# ---------------------------------------------------------
# Root Endpoint
# ---------------------------------------------------------

@app.get("/")
def root():
    return {
        "name": "Enterprise BI Agent",
        "status": "running",
    }


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "service": "enterprise-bi-agent",
    }
# ---------------------------------------------------------
# Query Endpoint
# ---------------------------------------------------------

@app.post("/query", response_model=QueryResponse)
def query_database(
    request: QueryRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
):

    if not request.question.strip():
        raise HTTPException(
            status_code=400,
            detail="Question cannot be empty.",
        )

    # Reject recognizable SQL-injection payloads before cache lookup or LLM generation.
    if is_sql_injection_attempt(request.question):
        return {
            "question": request.question,
            "status": "rejected",
            "sql": "",
            "result": [],
            "error": (
                "The question contains SQL-injection syntax and was rejected. "
                "Submit a natural-language analytical question without SQL payloads."
            ),
            "retries": 0,
            "cache_hit": False,
            "thread_id": str(uuid4()),
            "approval_required": False,
            "approval_status": "not_required",
        }

    # Reject data-changing intent before cache lookup or LLM generation.
    # SQL validation remains a second, independent safety boundary.
    if is_destructive_request(request.question):
        return {
            "question": request.question,
            "status": "rejected",
            "sql": "",
            "result": [],
            "error": (
                "Data-changing requests are not supported. "
                "This assistant only accepts read-only analytical queries."
            ),
            "retries": 0,
            "cache_hit": False,
            "thread_id": str(uuid4()),
            "approval_required": False,
            "approval_status": "not_required",
        }

    try:

        # -------------------------------------------------
        # Initial Agent State
        # -------------------------------------------------

        initial_state = {
            "user_question": request.question,
            "user_role": current_user.role,
            "schema_context": "",
            "generated_sql": "",
            "validation_error": "",
            "authorization_error": "",
            "execution_error": "",
            "query_result": [],
            "retry_count": 0,
            "expected_result": [],
            "evaluation_mode": False,
            "approval_required": False,
            "approval_status": "",
            "cache_hit": False,
            "cache_key": "",
            "retrieval_relevant": False,
            "retrieval_score": 0.0,
            "retrieval_error": "",
            "generation_refusal": False,
            "refusal_message": "",
        }

        # -------------------------------------------------
        # Create persistent LangGraph thread
        # -------------------------------------------------

        thread_id = str(uuid4())

        _register_thread_owner(thread_id, current_user.user_id)

        config = {
            "configurable": {
                "thread_id": thread_id,
            }
        }

        # -------------------------------------------------
        # Run Agent
        # -------------------------------------------------

        result = graph.invoke(
            initial_state,
            config,
        )

        # -------------------------------------------------
        # Error Handling
        # -------------------------------------------------

        error = _public_query_error(result)

        # -------------------------------------------------
        # API Response
        # -------------------------------------------------

        return {
            "question": request.question,
            "status": get_query_status(result),
            "sql": _public_query_sql(result),
            "result": result.get("query_result", []),
            "error": error,
            "retries": result.get("retry_count", 0),
            "cache_hit": result.get("cache_hit", False),
            "thread_id": thread_id,
            "approval_required": result.get(
                "approval_required",
                False,
            ),
            "approval_status": result.get(
                "approval_status",
                "",
            ),
        }

    except Exception as e:

        raise HTTPException(
            status_code=500,
            detail=f"Agent execution failed: {str(e)}",
        )


# ---------------------------------------------------------
# Human Approval Endpoint
# ---------------------------------------------------------

@app.post("/approve")
def approve_query(
    thread_id: str,
    request: ApprovalRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
):

    if not _user_owns_thread(thread_id, current_user.user_id):
        raise HTTPException(status_code=404, detail="Approval thread not found.")

    try:

        result = graph.invoke(
            Command(
                resume=request.approved
            ),
            {
                "configurable": {
                    "thread_id": thread_id,
                }
            },
        )

        # -------------------------------------------------
        # Error Handling
        # -------------------------------------------------

        error = _public_query_error(result)

        # -------------------------------------------------
        # Approval Response
        # -------------------------------------------------

        return {
            "thread_id": thread_id,
            "sql": _public_query_sql(result),
            "result": result.get(
                "query_result",
                [],
            ),
            "error": error,
            "approval_status": result.get(
                "approval_status",
                "",
            ),
            "approval_required": _approval_is_required(
                result.get("approval_status", ""),
                result.get("approval_required", False),
            ),
            "retries": result.get(
                "retry_count",
                0,
            ),
            "cache_hit": result.get(
                "cache_hit",
                False,
            ),
        }

    except Exception as e:

        raise HTTPException(
            status_code=500,
            detail=f"Approval failed: {str(e)}",
        )