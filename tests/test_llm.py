import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from llm import extract_sql

# these tests don't load the model, they only check that we cut the SQL out correctly


def test_plain_sql():
    assert extract_sql("SELECT COUNT(*) FROM students") == "SELECT COUNT(*) FROM students"


def test_code_block():
    text = "Here is the query:\n```sql\nSELECT * FROM courses;\n```"
    assert extract_sql(text) == "SELECT * FROM courses"


def test_model_keeps_writing_after_the_query():
    # this is what really happened on Colab with the one-shot prompt
    text = ("SELECT COUNT(*) FROM students WHERE dept_id = 3\n"
            "Question: كام طالب في قسم الفيزياء؟\n"
            "SQL: SELECT ...")
    assert extract_sql(text) == "SELECT COUNT(*) FROM students WHERE dept_id = 3"


def test_starts_with_sql_label():
    assert extract_sql("SQL: SELECT 1") == "SELECT 1"


def test_only_first_query():
    assert extract_sql("SELECT 1; DROP TABLE students;") == "SELECT 1"


def test_multi_line_query_is_kept():
    text = "SELECT name_ar\nFROM departments\nWHERE dept_id = 1"
    assert extract_sql(text) == text
