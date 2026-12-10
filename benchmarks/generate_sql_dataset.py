"""
Generate 150 deterministic SQL correctness cases for Orka.ai.
Run from the repository root:
    python benchmarks/generate_sql_dataset.py

Reads data/sample_warehouse.duckdb in read-only mode.
Writes benchmarks/datasets/sql_correctness_150.json.
No LLM or network calls are made.
"""
import json
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
import duckdb

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "sample_warehouse.duckdb"
OUTPUT_PATH = ROOT / "benchmarks" / "datasets" / "sql_correctness_150.json"

BASE_QUERIES = [
    ("List all customers", "SELECT customer_id, customer_name, country, signup_date FROM customers"),
    ("List all products", "SELECT product_id, product_name, category, price FROM products"),
    ("List all orders", "SELECT order_id, customer_id, order_date, status FROM orders"),
    ("List all order items", "SELECT order_id, product_id, quantity FROM order_items"),
    ("Find customers in India", "SELECT customer_id, customer_name FROM customers WHERE country = 'India'"),
    ("Find customers in the USA", "SELECT customer_id, customer_name FROM customers WHERE country = 'USA'"),
    ("Find customers in the UK", "SELECT customer_id, customer_name FROM customers WHERE country = 'UK'"),
    ("Find customers in Germany", "SELECT customer_id, customer_name FROM customers WHERE country = 'Germany'"),
    ("Find products in Electronics", "SELECT product_id, product_name, price FROM products WHERE category = 'Electronics'"),
    ("Find products in Accessories", "SELECT product_id, product_name, price FROM products WHERE category = 'Accessories'"),
    ("Find products in Audio", "SELECT product_id, product_name, price FROM products WHERE category = 'Audio'"),
    ("Find products priced above 100", "SELECT product_name, price FROM products WHERE price > 100"),
    ("Find products priced at or below 50", "SELECT product_name, price FROM products WHERE price <= 50"),
    ("Find completed orders", "SELECT order_id, customer_id, order_date FROM orders WHERE status = 'Completed'"),
    ("Find cancelled orders", "SELECT order_id, customer_id, order_date FROM orders WHERE status = 'Cancelled'"),
    ("Count customers by country", "SELECT country, COUNT(*) AS customer_count FROM customers GROUP BY country"),
    ("Count products by category", "SELECT category, COUNT(*) AS product_count FROM products GROUP BY category"),
    ("Count orders by status", "SELECT status, COUNT(*) AS order_count FROM orders GROUP BY status"),
    ("Calculate average product price by category", "SELECT category, AVG(price) AS average_price FROM products GROUP BY category"),
    ("Calculate minimum and maximum product price", "SELECT MIN(price) AS min_price, MAX(price) AS max_price FROM products"),
    ("Calculate total units sold per product", "SELECT product_id, SUM(quantity) AS units_sold FROM order_items GROUP BY product_id"),
    ("Calculate total units per order", "SELECT order_id, SUM(quantity) AS units FROM order_items GROUP BY order_id"),
    ("Join products to order items", "SELECT p.product_name, oi.order_id, oi.quantity FROM order_items oi JOIN products p ON oi.product_id = p.product_id"),
    ("Join customers to orders", "SELECT c.customer_name, o.order_id, o.status FROM customers c JOIN orders o ON c.customer_id = o.customer_id"),
    ("Show order line revenue", "SELECT oi.order_id, p.product_name, oi.quantity, oi.quantity * p.price AS line_revenue FROM order_items oi JOIN products p ON oi.product_id = p.product_id"),
    ("Calculate revenue by product", "SELECT p.product_name, SUM(oi.quantity * p.price) AS revenue FROM order_items oi JOIN products p ON oi.product_id = p.product_id GROUP BY p.product_name"),
    ("Calculate revenue by order", "SELECT oi.order_id, SUM(oi.quantity * p.price) AS revenue FROM order_items oi JOIN products p ON oi.product_id = p.product_id GROUP BY oi.order_id"),
    ("Calculate completed revenue by customer", "SELECT c.customer_name, SUM(oi.quantity * p.price) AS revenue FROM customers c JOIN orders o ON c.customer_id = o.customer_id JOIN order_items oi ON o.order_id = oi.order_id JOIN products p ON oi.product_id = p.product_id WHERE o.status = 'Completed' GROUP BY c.customer_name"),
    ("Calculate completed revenue by country", "SELECT c.country, SUM(oi.quantity * p.price) AS revenue FROM customers c JOIN orders o ON c.customer_id = o.customer_id JOIN order_items oi ON o.order_id = oi.order_id JOIN products p ON oi.product_id = p.product_id WHERE o.status = 'Completed' GROUP BY c.country"),
    ("Find customers with completed orders", "SELECT DISTINCT c.customer_id, c.customer_name FROM customers c JOIN orders o ON c.customer_id = o.customer_id WHERE o.status = 'Completed'"),
]

def json_value(value):
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, tuple):
        return [json_value(v) for v in value]
    if isinstance(value, list):
        return [json_value(v) for v in value]
    if isinstance(value, dict):
        return {k: json_value(v) for k, v in value.items()}
    return value

def main():
    if not DB_PATH.exists():
        raise FileNotFoundError(f"Database not found: {DB_PATH}")
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(DB_PATH), read_only=True)
    cases = []
    try:
        case_id = 1
        for question, base_sql in BASE_QUERIES:
            for limit in range(1, 6):
                sql = f"{base_sql} LIMIT {limit}"
                cursor = con.execute(sql)
                columns = [column[0] for column in cursor.description]
                rows = cursor.fetchall()
                cases.append({
                    "id": f"SQL-{case_id:03d}",
                    "category": "sql_correctness",
                    "question": f"{question} (maximum {limit} rows).",
                    "sql": sql,
                    "expected_columns": columns,
                    "expected_result": json_value(rows),
                    "expected_row_count": len(rows),
                    "source": "local_duckdb_execution",
                })
                case_id += 1
    finally:
        con.close()

    if len(cases) != 150:
        raise RuntimeError(f"Expected 150 cases, generated {len(cases)}")
    payload = {
        "benchmark": "Orka.ai SQL Correctness",
        "version": "1.0",
        "case_count": len(cases),
        "database": "data/sample_warehouse.duckdb",
        "generation_method": "Expected results captured from local DuckDB; no LLM calls.",
        "cases": cases,
    }
    OUTPUT_PATH.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Generated {len(cases)} cases.")
    print(f"Output: {OUTPUT_PATH}")
    print(f"Unique SQL statements: {len({case['sql'] for case in cases})}")

if __name__ == "__main__":
    main()
