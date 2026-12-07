import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "eval"))

import evaluate  # noqa: E402
import error_analysis  # noqa: E402
import llm  # noqa: E402


SAMPLE_Q = {
    "id": "q001",
    "group_id": "g001",
    "dialect": "msa",
    "difficulty": "easy",
    "category": "answerable",
    "question": "كم عدد الطلاب في الجامعة؟",
    "gold_sql": "SELECT COUNT(*) FROM students",
}


def test_score_question_records_validity_and_latency(monkeypatch):
    monkeypatch.setattr(llm, "generate", lambda prompt: "SELECT COUNT(*) FROM students")
    row = evaluate.score_question(SAMPLE_Q, use_linker=True)
    assert row["syntax_valid"] is True
    assert row["exec_valid"] is True
    assert row["correct"] is True
    assert row["total_s"] >= 0.0
    assert {"prompt_s", "model_s", "db_s", "total_s"}.issubset(row.keys())


def test_score_question_separates_syntax_from_exec(monkeypatch):
    # Syntactically valid SQL referencing a nonexistent table
    monkeypatch.setattr(llm, "generate", lambda prompt: "SELECT name FROM no_table")
    row = evaluate.score_question(SAMPLE_Q, use_linker=True)
    assert row["syntax_valid"] is True
    assert row["exec_valid"] is False
    assert row["correct"] is False

    # Malformed SQL
    monkeypatch.setattr(llm, "generate", lambda prompt: "SELECT FROM WHERE")
    bad = evaluate.score_question(SAMPLE_Q, use_linker=True)
    assert bad["syntax_valid"] is False
    assert bad["exec_valid"] is False
    assert bad["correct"] is False

    # Executes cleanly but returns wrong answer
    monkeypatch.setattr(llm, "generate", lambda prompt: "SELECT COUNT(*) FROM departments")
    wrong = evaluate.score_question(SAMPLE_Q, use_linker=True)
    assert wrong["syntax_valid"] is True
    assert wrong["exec_valid"] is True
    assert wrong["correct"] is False


def test_error_analysis_detects_extra_column_and_syntax_error():
    meta = {"dialect": "msa", "difficulty": "medium", "skills": ["group_by"]}
    extra = {
        "id": "q088",
        "question": "ما أكثر ثلاث مدن ينتمي إليها الطلاب؟",
        "gold": "SELECT city FROM students GROUP BY city ORDER BY COUNT(*) DESC LIMIT 3",
        "pred": "SELECT city , COUNT(*) FROM students GROUP BY city ORDER BY COUNT(*) DESC LIMIT 3",
        "ok": False,
    }
    assert error_analysis.classify_failure(extra, meta) == "extra_output_column"

    bad_syntax = {**extra, "pred": "SELECT FROM WHERE"}
    assert error_analysis.classify_failure(bad_syntax, meta) == "syntax_error"

