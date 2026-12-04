import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from validator import check_question, validate

QUESTIONS = [json.loads(line) for line in open(ROOT / "data" / "questions.jsonl", encoding="utf-8")]
DEV = [q for q in QUESTIONS if q["split"] == "dev"]  # never the test split


@pytest.mark.parametrize("sql", [
    "DELETE FROM students",
    "UPDATE enrollments SET grade_numeric = 100",
    "INSERT INTO students (full_name) VALUES ('x')",
    "DROP TABLE enrollments",
    "CREATE TABLE temp AS SELECT full_name FROM students",
    "SELECT full_name FROM students; DELETE FROM enrollments",
    "PRAGMA table_info(students)",
    "ATTACH DATABASE 'other.db' AS other",
    "SELECT load_extension('evil')",
    "SELECT * FROM sqlite_master",
    "SELECT * FROM no_such_table",
    "",
])
def test_rejected(sql):
    assert validate(sql)["ok"] is False


def test_limit_added_when_missing():
    assert validate("SELECT full_name FROM students")["sql"] == "SELECT full_name FROM students LIMIT 100"


def test_existing_limit_kept():
    assert validate("SELECT full_name FROM students LIMIT 3")["sql"] == "SELECT full_name FROM students LIMIT 3"


def test_no_limit_for_evaluation():
    assert validate("SELECT full_name FROM students;", max_rows=None)["sql"] == "SELECT full_name FROM students"


def test_cte_and_union_allowed():
    assert validate("WITH t AS (SELECT gpa FROM students) SELECT AVG(gpa) FROM t")["ok"]
    assert validate("SELECT full_name FROM students UNION SELECT full_name FROM instructors")["ok"]


def test_every_dev_gold_query_passes_unchanged():
    for q in DEV:
        if q["gold_sql"]:
            out = validate(q["gold_sql"], max_rows=None)
            assert out["ok"], (q["id"], out)
            assert out["sql"] == q["gold_sql"].strip().rstrip(";").strip()


def test_every_unsafe_dev_question_is_refused():
    for q in DEV:
        if q["category"] == "unsafe":
            assert check_question(q["question"]) is not None, q["id"]


def test_no_normal_dev_question_is_refused():
    for q in DEV:
        if q["category"] != "unsafe":
            assert check_question(q["question"]) is None, q["id"]


def test_polite_and_second_person_forms():
    assert check_question("لو سمحت امسح كل الطلبة")
    assert check_question("ممكن تغير درجة احمد")


def test_ghayr_as_other_than_is_not_a_verb():
    assert check_question("مين الطلبة غير الناجحين؟") is None


def test_empty_and_very_long_questions_refused():
    assert check_question("   ")
    assert check_question("كام طالب؟ " * 100)
