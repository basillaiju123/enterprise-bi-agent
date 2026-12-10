
import json
from collections import Counter
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "sample_warehouse.duckdb"
DATASET_PATH = ROOT / "benchmarks" / "datasets" / "sql_correctness_150.json"
REPORT_PATH = ROOT / "benchmarks" / "results" / "sql_correctness_150_report.json"


def normalize(value):
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (tuple, list)):
        return [normalize(v) for v in value]
    if isinstance(value, dict):
        return {k: normalize(v) for k, v in value.items()}
    return value


def row_key(row):
    return json.dumps(normalize(row), sort_keys=True, ensure_ascii=False)


def main():
    if not DB_PATH.exists():
        raise FileNotFoundError(f"Database not found: {DB_PATH}")

    if not DATASET_PATH.exists():
        raise FileNotFoundError(f"Dataset not found: {DATASET_PATH}")

    dataset = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    cases = dataset["cases"]

    connection = duckdb.connect(str(DB_PATH), read_only=True)

    results = []
    passed = 0
    failed = 0

    try:
        for case in cases:
            try:
                cursor = connection.execute(case["sql"])

                actual_columns = [
                    column[0] for column in cursor.description
                ]
                actual_rows = [
                    normalize(row) for row in cursor.fetchall()
                ]

                expected_columns = case["expected_columns"]
                expected_rows = case["expected_result"]

                columns_match = actual_columns == expected_columns

                rows_match = (
                    Counter(row_key(row) for row in actual_rows)
                    == Counter(row_key(row) for row in expected_rows)
                )

                count_match = (
                    len(actual_rows) == case["expected_row_count"]
                )

                if columns_match and rows_match and count_match:
                    passed += 1
                    results.append({
                        "id": case["id"],
                        "status": "PASS"
                    })
                else:
                    failed += 1
                    results.append({
                        "id": case["id"],
                        "status": "FAIL",
                        "columns_match": columns_match,
                        "rows_match": rows_match,
                        "count_match": count_match,
                        "expected_rows": expected_rows,
                        "actual_rows": actual_rows
                    })

            except Exception as exc:
                failed += 1
                results.append({
                    "id": case.get("id", "UNKNOWN"),
                    "status": "ERROR",
                    "detail": f"{type(exc).__name__}: {exc}"
                })

    finally:
        connection.close()

    total = len(cases)
    pass_rate = round(passed / total * 100, 2) if total else 0

    report = {
        "benchmark": "Orka.ai SQL Correctness",
        "total": total,
        "passed": passed,
        "failed_or_errored": failed,
        "pass_rate_percent": pass_rate,
        "results": results
    }

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(
        json.dumps(report, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )

    print("\n========== SQL CORRECTNESS RESULTS ==========")
    print(f"Total cases: {total}")
    print(f"Passed: {passed}")
    print(f"Failed/errors: {failed}")
    print(f"Pass rate: {pass_rate}%")
    print(f"Report saved: {REPORT_PATH}")

    if failed:
        print("\nFailing cases:")
        for result in results:
            if result["status"] != "PASS":
                print(result)


if __name__ == "__main__":
    main()

