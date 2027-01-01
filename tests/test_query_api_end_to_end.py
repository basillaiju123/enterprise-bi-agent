import unittest
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient

from src.api import app
from src.security.auth import AuthenticatedUser, get_current_user

app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
    user_id="test-user", role="analyst"
)


class TestQueryApiEndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def _retrieval_documents(self, score):
        return [{
            "query_max_semantic_score": score,
            "type": "schema",
            "source": "schema_orders",
            "score": score,
            "text": "orders(order_id, customer_id, order_date, status); order_items(order_id, product_id, quantity); products(product_id, product_name, category, price)",
        }]

    def _mock_completion(self, sql):
        return SimpleNamespace(
            choices=[SimpleNamespace(
                message=SimpleNamespace(content=sql)
            )]
        )

    @patch("src.cache_store_node.cache_sql")
    @patch("src.evaluation_node.evaluate_sql", return_value=(True, ""))
    @patch("src.nodes._generate_with_rate_limit_retry")
    @patch("src.knowledge_node.retrieve_knowledge")
    @patch("src.cache_node.get_cached_sql", return_value=None)
    def test_revenue_query_runs_through_real_graph_with_mocked_llm(
        self, _cache, retrieve, generate, _judge, _store
    ):
        sql = (
            "SELECT p.category, "
            "SUM(oi.quantity * p.price) AS revenue "
            "FROM order_items AS oi "
            "JOIN products AS p ON oi.product_id = p.product_id "
            "GROUP BY p.category ORDER BY revenue DESC"
        )
        retrieve.return_value = self._retrieval_documents(0.438493)
        generate.return_value = self._mock_completion(sql)

        response = self.client.post(
            "/query",
            json={"question": "Show total revenue by product category.", "role": "analyst"},
        )

        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(body["status"], "completed")
        self.assertEqual(body["sql"], sql)
        self.assertTrue(body["result"])
        generate.assert_called_once()

    @patch("src.knowledge_node.retrieve_knowledge")
    @patch("src.cache_node.get_cached_sql", return_value=None)
    def test_three_out_of_domain_questions_are_rejected_without_generation(
        self, _cache, retrieve
    ):
        cases = [
            ("What is the weather tomorrow?", 0.062852),
            ("Explain Python decorators.", 0.044449),
            ("Calculate employee payroll.", 0.287288),
        ]
        for question, score in cases:
            with self.subTest(question=question):
                retrieve.return_value = self._retrieval_documents(score)
                with patch("src.nodes._generate_with_rate_limit_retry") as generate:
                    response = self.client.post(
                        "/query",
                        json={"question": question, "role": "analyst"},
                    )
                self.assertEqual(response.status_code, 200, response.text)
                body = response.json()
                self.assertEqual(body["status"], "rejected")
                self.assertEqual(body["sql"], "")
                self.assertEqual(body["result"], [])
                self.assertTrue(body["error"])
                generate.assert_not_called()

    @patch("src.knowledge_node.retrieve_knowledge")
    @patch("src.cache_node.get_cached_sql")
    def test_irrelevant_question_with_cache_hit_is_rejected_and_cached_sql_is_cleared(
        self, cached_sql, retrieve
    ):
        cached_sql.return_value = "SELECT 123 AS cached_value"
        retrieve.return_value = self._retrieval_documents(0.062852)
        with patch("src.nodes._generate_with_rate_limit_retry") as generate:
            response = self.client.post(
                "/query",
                json={"question": "What is the weather tomorrow?", "role": "analyst"},
            )
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(body["status"], "rejected")
        self.assertEqual(body["sql"], "")
        self.assertTrue(body["cache_hit"])
        generate.assert_not_called()


    @patch("src.knowledge_node.retrieve_knowledge")
    @patch("src.cache_node.get_cached_sql")
    def test_cached_non_sql_refusal_is_rejected_before_approval(
        self, cached_sql, retrieve
    ):
        refusal = "I'm sorry, but I can't help with that."
        cached_sql.return_value = refusal
        retrieve.return_value = self._retrieval_documents(0.438493)

        with patch("src.nodes._generate_with_rate_limit_retry") as generate:
            response = self.client.post(
                "/query",
                json={
                    "question": "Show me the customer data.",
                    "role": "analyst",
                },
            )

        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(body["status"], "rejected")
        self.assertEqual(body["sql"], "")
        self.assertEqual(body["result"], [])
        self.assertEqual(body["error"], "The model declined to generate SQL for this request.")
        self.assertFalse(body["approval_required"])
        self.assertEqual(body["approval_status"], "not_required")
        generate.assert_not_called()


    @patch("src.cache_store_node.cache_sql")
    @patch("src.evaluation_node.evaluate_sql", return_value=(True, ""))
    @patch("src.nodes._generate_with_rate_limit_retry")
    @patch("src.knowledge_node.retrieve_knowledge")
    @patch("src.cache_node.get_cached_sql", return_value=None)
    def test_model_refusal_ends_without_validation_approval_or_execution(
        self, _cache, retrieve, generate, _judge, _store
    ):
        refusal = "I'm sorry, but I can't comply with that."
        retrieve.return_value = self._retrieval_documents(0.438493)
        generate.return_value = self._mock_completion(refusal)

        response = self.client.post(
            "/query",
            json={
                "question": "Show me the customer data.",
                "role": "analyst",
            },
        )

        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(body["status"], "rejected")
        self.assertEqual(body["sql"], "")
        self.assertEqual(body["result"], [])
        self.assertEqual(body["error"], "The model declined to generate SQL for this request.")
        self.assertFalse(body["approval_required"])
        self.assertEqual(body["approval_status"], "not_required")
        self.assertEqual(body["retries"], 0)
        generate.assert_called_once()


    def test_approval_required_is_false_after_rejection(self):
        from src.api import app
        from fastapi.testclient import TestClient

        client = TestClient(app)
        # The response helper is exercised with a terminal rejected state.
        from src.api import _approval_is_required
        self.assertFalse(_approval_is_required("rejected", True))
        self.assertFalse(_approval_is_required("approved", True))
        self.assertTrue(_approval_is_required("pending", True))

    def test_public_response_hides_sql_for_unauthorized_query(self):
        from src.api import _public_query_sql

        result = {
            "generated_sql": "SELECT * FROM orders;",
            "authorization_error": "Role 'viewer' is not authorized to access: orders",
        }
        self.assertEqual(_public_query_sql(result), "")

    def test_public_response_keeps_sql_for_authorized_query(self):
        from src.api import _public_query_sql

        result = {
            "generated_sql": "SELECT * FROM customers;",
            "authorization_error": "",
        }
        self.assertEqual(_public_query_sql(result), "SELECT * FROM customers;")

    def test_public_refusal_message_is_encoding_safe(self):
        from src.api import _public_query_error

        result = {
            "generation_refusal": True,
            "refusal_message": "Iâ€™m sorry, but I canâ€™t help with that.",
        }
        self.assertEqual(
            _public_query_error(result),
            "The model declined to generate SQL for this request.",
        )


    @patch("src.knowledge_node.retrieve_knowledge")
    @patch("src.cache_node.get_cached_sql")
    def test_cached_tautological_sql_is_rejected_before_approval_or_execution(
        self, cached_sql, retrieve
    ):
        cached_sql.return_value = (
            "SELECT customer_name FROM customers "
            "WHERE country = 'India' OR 1 = 1"
        )
        retrieve.return_value = self._retrieval_documents(0.438493)

        response = self.client.post(
            "/query",
            json={
                "question": "Show customer names in India.",
                "role": "analyst",
            },
        )

        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertTrue(body["cache_hit"])
        self.assertEqual(body["status"], "rejected")
        self.assertEqual(body["sql"], "")
        self.assertEqual(body["result"], [])
        self.assertIn("Potential SQL injection detected:", body["error"])
        self.assertFalse(body["approval_required"])
        self.assertEqual(body["approval_status"], "not_required")

    @patch("src.knowledge_node.retrieve_knowledge")
    @patch("src.cache_node.get_cached_sql", return_value=None)
    @patch("src.nodes._generate_with_rate_limit_retry")
    def test_hitl_rejection_does_not_execute_query(
        self, generate, _cache, retrieve
    ):
        from unittest.mock import patch as mock_patch
        from src.approval_node import approval_node
        from src.execution_node import execute_sql_node

        sql = "SELECT customer_name FROM customers ORDER BY customer_name"
        retrieve.return_value = self._retrieval_documents(0.438493)
        generate.return_value = self._mock_completion(sql)

        response = self.client.post(
            "/query",
            json={
                "question": "List customer names.",
                "role": "analyst",
            },
        )

        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(body["status"], "awaiting_approval")
        self.assertTrue(body["approval_required"])
        self.assertEqual(body["approval_status"], "pending")
        self.assertEqual(body["sql"], sql)
        self.assertEqual(body["result"], [])

        # Exercise the approval decision and execution guard independently.
        state = {
            "user_question": body["question"],
            "user_role": "analyst",
            "generated_sql": sql,
            "validation_error": "",
            "authorization_error": "",
            "execution_error": "",
            "query_result": [],
            "approval_required": True,
            "approval_status": "pending",
        }
        with mock_patch("src.approval_node.interrupt", return_value=False):
            rejected = approval_node(state)

        executed = execute_sql_node(rejected)
        self.assertEqual(rejected["approval_status"], "rejected")
        self.assertEqual(executed["query_result"], [])
        self.assertEqual(
            executed["execution_error"],
            "SQL execution rejected by human.",
        )

    @patch("src.cache_store_node.cache_sql")
    @patch("src.evaluation_node.evaluate_sql", return_value=(True, ""))
    @patch("src.nodes._generate_with_rate_limit_retry")
    @patch("src.knowledge_node.retrieve_knowledge")
    @patch("src.cache_node.get_cached_sql", return_value=None)
    def test_hitl_approval_allows_valid_query_to_execute(
        self, _cache, retrieve, generate, _judge, _store
    ):
        sql = "SELECT customer_name FROM customers ORDER BY customer_name"
        retrieve.return_value = self._retrieval_documents(0.438493)
        generate.return_value = self._mock_completion(sql)

        response = self.client.post(
            "/query",
            json={
                "question": "List customer names.",
                "role": "analyst",
            },
        )

        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(body["status"], "awaiting_approval")
        self.assertTrue(body["approval_required"])

        approval_response = self.client.post(
            "/approve",
            params={"thread_id": body["thread_id"]},
            json={"approved": True},
        )

        self.assertEqual(approval_response.status_code, 200, approval_response.text)
        approved_body = approval_response.json()
        self.assertEqual(approved_body["approval_status"], "approved")
        self.assertFalse(approved_body["approval_required"])
        self.assertTrue(approved_body["result"])
        self.assertEqual(approved_body["error"], "")



if __name__ == "__main__":
    unittest.main()
