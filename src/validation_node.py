from langfuse import observe

from src.graph_state import AgentState
from src.guardrails.validator import validate_sql
from src.security.sql_authorizer import authorize_sql


def _looks_like_model_refusal(text: str) -> bool:
    normalized = text.strip().lower()
    return normalized.startswith((
        "i'm sorry",
        "i am sorry",
        "sorry,",
        "i cannot",
        "i can't",
        "i am unable",
        "i'm unable",
        "i won't",
        "i will not",
    ))


@observe(name="validate_sql")
def validate_sql_node(state: AgentState) -> AgentState:
    sql = state.get("generated_sql", "")
    is_valid, message = validate_sql(sql)

    if is_valid:
        is_authorized, authorization_message = authorize_sql(
            sql,
            state.get("user_role", "analyst"),
        )
        if not is_authorized:
            return {
                **state,
                "validation_error": "",
                "authorization_error": authorization_message,
                "approval_required": False,
                "approval_status": "not_required",
                "generation_refusal": False,
                "refusal_message": "",
            }

        return {
            **state,
            "validation_error": "",
            "authorization_error": "",
            "generation_refusal": False,
            "refusal_message": "",
        }

    # Defense in depth: even if generation routing is bypassed (for example
    # by a cache path or a stale graph), non-SQL model refusals must never
    # reach HITL approval or database execution.
    if _looks_like_model_refusal(sql):
        return {
            **state,
            "generated_sql": "",
            "generation_refusal": True,
            "refusal_message": sql.strip(),
            "validation_error": "",
            "approval_required": False,
            "approval_status": "not_required",
        }

    # Suspicious tautologies are rejected before HITL; do not expose the
    # generated statement as an approvable query.
    if message.startswith("Potential SQL injection detected:"):
        return {
            **state,
            "generated_sql": "",
            "validation_error": message,
            "approval_required": False,
            "approval_status": "not_required",
        }

    # Invalid SQL is rejected here rather than being sent to the approval
    # node. Approval is only meaningful for syntactically valid SQL.
    return {
        **state,
        "validation_error": message,
        "approval_required": False,
        "approval_status": "not_required",
    }
