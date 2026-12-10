# Orka.ai Benchmark Report

## Executive summary

The planned deterministic benchmark suite for Orka.ai completed with **500/500 target cases passing** across seven categories.

| Category | Target cases | Recorded result |
|---|---:|---:|
| SQL correctness and DuckDB execution | 150 | 150 passed |
| SQL security and guardrails | 100 | 100 passed |
| Role-based table authorization (RBAC) | 75 | 75 passed |
| Hybrid RAG retrieval ranking | 50 | 50 passed |
| Workflow routing, HITL, and result evaluation | 50 | 50 passed |
| Semantic cache behavior | 50 | 50 passed |
| FastAPI endpoint reliability | 25 | 25 passed |
| **Total** | **500** | **500 passed** |

The recorded category runs were performed separately. Pytest output for parameterized categories also included additional dataset-integrity or supporting checks; those additional pytest items are not included in the 500-case target count.

## What was tested

### 1. SQL correctness and DuckDB execution — 150 cases

- Executed generated read-only SQL against the sample DuckDB warehouse.
- Compared returned columns, row counts, and result rows against expected results.
- Used deterministic ordering to avoid unstable row-order comparisons.
- Dataset construction used 30 base query patterns with five LIMIT variants each.

**Interpretation:** 150 SQL test statements were exercised, but they represent 30 underlying query patterns rather than 150 fully independent business-question patterns.

### 2. SQL security and guardrails — 100 cases

- Exercised accepted read-only SELECT statements.
- Exercised rejected modifying, destructive, invalid, and multi-statement SQL.
- Tested the current validator's single-SELECT policy. UNION is rejected by the current implementation because the parsed root expression is not a plain SELECT.

### 3. RBAC — 75 cases

- Tested 25 SQL patterns against three roles: admin, analyst, and viewer.
- Covered table access, aliases, joins, aggregations, subqueries, and authorization boundaries.
- Verified viewer restrictions against tables outside its allowed set.

### 4. RAG retrieval — 50 cases

- Tested top-k behavior and Reciprocal Rank Fusion ordering.
- Used mocked Qdrant and BM25 components for deterministic tests.

**Limitation:** These tests validate retrieval orchestration and ranking behavior, not semantic relevance of a live Qdrant index or embedding model on a representative external evaluation set.

### 5. Workflow and HITL — 50 cases

- Tested workflow routing, retry/failure decisions, human-approval decisions, and result comparison.
- Checked deterministic evaluation behavior and isolated the LLM judge path with mocks.

**Limitation:** This category tests workflow components and decisions deterministically; it is not a load test or a complete production end-to-end test against live external services.

### 6. Semantic cache — 50 cases

- Tested cache-key normalization, similarity hit/miss behavior, role scoping, replacement, threshold behavior, and SQLite storage integrity.
- Used a temporary SQLite database and mocked embeddings to avoid model downloads and external API calls.

### 7. FastAPI reliability — 25 cases

- Tested supported roles, blank and malformed requests, invalid roles, response contract fields, error mapping, thread IDs, and approval/resume behavior.
- Mocked the LangGraph invocation so endpoint tests do not require Groq or live infrastructure.

## Reproducibility

The six pytest benchmark modules are in `tests/benchmark/`:

```powershell
python -m pytest tests/benchmark/test_guardrails_100.py -v
python -m pytest tests/benchmark/test_rbac_75.py -v
python -m pytest tests/benchmark/test_rag_50.py -v
python -m pytest tests/benchmark/test_workflow_50.py -v
python -m pytest tests/benchmark/test_cache_50.py -v
python -m pytest tests/benchmark/test_api_25.py -v
```

Run the six pytest modules together:

```powershell
python -m pytest tests/benchmark -v
```

### SQL correctness artifact availability and reproduction

The local SQL correctness artifacts have now been inspected:

- Dataset: `benchmarks/datasets/sql_correctness_150.json` (150 cases).
- Runner: `benchmarks/run_sql_correctness.py`.
- Result: `benchmarks/results/sql_correctness_150_report.json`.
- Generator: `benchmarks/generate_sql_dataset.py`.

The supplied report records **150/150 passed (100.0%)**, with zero failed or errored cases. The runner compares result column names, row counts, and result rows against expected values using the local DuckDB warehouse. The dataset describes deterministic expected results captured from DuckDB using `ORDER BY ALL`. The 150 cases are 30 underlying query patterns with five LIMIT variants each, so they are not 150 independent business-question patterns.

These files are present in the developer's local working tree but were not found on GitHub `main` when this report was updated. To publish the reproducibility artifacts, stage only these files from the repository root:

```powershell
git add benchmarks/generate_sql_dataset.py benchmarks/run_sql_correctness.py benchmarks/datasets/sql_correctness_150.json benchmarks/results/sql_correctness_150_report.json
git diff --cached --stat
git diff --cached --check
git commit -m "test: add reproducible 150-case SQL benchmark"
git push origin main
```

Review the staged diff before committing. Do not stage the entire `benchmarks/results/` directory: it contains experimental Groq runs, partial checkpoints, and diagnostic outputs that are not required to reproduce this SQL correctness result.

After the files are pushed, reproduce the benchmark from the repository root after installing dependencies and creating the sample warehouse:

```powershell
python create_database.py
python benchmarks/run_sql_correctness.py
```

The runner writes its report to `benchmarks/results/sql_correctness_150_report.json`. The generator is included for transparency; the checked-in JSON dataset is the fixed input used by the runner.

The six pytest modules above are separately committed under `tests/benchmark/` and exercise the other deterministic benchmark categories, subject to installing the project's test dependencies and preparing the expected local environment.

## Live Groq evaluation

The repository includes a separate **100-question live Groq evaluation**:

- Dataset: `benchmarks/datasets/groq_eval_100.json`
- Runner: `benchmarks/run_groq_eval.py`
- Evaluation path: real LangGraph SQL generation, local RAG retrieval, DuckDB execution, and comparison against gold-query results.

The latest completed full evaluation achieved **100/100 passed (100%)**, under run ID `final-full-100-v4`. The run initially paused after 60 passed cases when the Groq daily quota was exhausted. It was resumed after quota reset with `--resume-partial`; previously passed cases were skipped and API-error cases were retried. The final completed run reported 100/100 passed.

Reproduce the evaluation from the repository root after configuring `GROQ_API_KEY`, preparing the sample warehouse, and populating the local RAG collection:

```powershell
python create_database.py
python -m src.rag.ingest
python benchmarks/run_groq_eval.py --dataset benchmarks/datasets/groq_eval_100.json --run-id my-run
```

To resume an interrupted run using its saved partial checkpoint:

```powershell
python benchmarks/run_groq_eval.py --dataset benchmarks/datasets/groq_eval_100.json --run-id my-run --resume-partial
```

The 100 questions are a controlled evaluation against the repository's synthetic sample warehouse, not a broad estimate of performance on arbitrary enterprise databases. The score is a benchmark pass rate, not a guarantee of general LLM accuracy. The detailed JSON output records generated SQL, results, status, attempted generation calls, token usage when returned by the API, and latency. The completed run's detailed JSON report is a local artifact and is not currently committed in this repository; consult that run's report for its exact token and latency metrics.

## Current test suite

The latest recorded local full-suite run completed with **398 passed and 3 subtests passed** in 21.51 seconds. Re-run the suite from the repository root with:

```powershell
python -m pytest -q tests
```

This test-suite result is separate from both the 500-case deterministic benchmark plan and the 100-question live Groq evaluation.
 
## Evaluation boundaries

This benchmark measures deterministic software behavior under controlled test conditions. It does **not** establish:

- 100% accuracy for newly generated LLM SQL.
- Live RAG relevance or production Qdrant quality.
- Production availability, throughput, concurrency, or latency SLAs.
- End-to-end reliability of Groq, Render, Vercel, Langfuse, or other external services.

Keep deterministic replay separate from fresh LLM evaluation. A previously recorded fresh-generation evaluation achieved **28/30 fully passed cases (93.3%)**. That result is a separate sample and must not be combined with the 500 deterministic benchmark cases or described as a 500-case LLM accuracy score.

A previous 30/30 deterministic replay result is also separate from this benchmark.

## Suggested interpretation

A defensible summary is:

> Built and executed a 500-case deterministic benchmark suite for an agentic BI platform, covering SQL execution, SQL guardrails, RBAC, RAG retrieval orchestration, workflow/HITL behavior, semantic caching, and FastAPI endpoint handling. All 500 planned cases passed under controlled test conditions.

When presenting this result, disclose the 30-base-pattern SQL dataset design and the mocked components described above.
