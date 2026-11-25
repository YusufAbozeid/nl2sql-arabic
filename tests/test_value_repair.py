import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from value_repair import normalize, repair_values


def test_normalize_drops_al_and_unifies_letters():
    assert normalize("الإسكندرية") == normalize("إسكندرية")
    assert normalize("الهندسة الكهربائية") == normalize("هندسة الكهربائية")


def test_missing_al_is_fixed():
    # real mistakes the model made on the dev set
    sql = "SELECT COUNT(*) FROM students WHERE city = 'جيزة'"
    assert "'الجيزة'" in repair_values(sql)

    sql = "SELECT dept_id FROM departments WHERE name_ar = 'ذكاء الاصطناعي'"
    assert "'الذكاء الاصطناعي'" in repair_values(sql)

    sql = "SELECT course_id FROM courses WHERE title_ar = 'تفاضل والتكامل 1'"
    assert "'التفاضل والتكامل 1'" in repair_values(sql)


def test_works_with_table_alias_and_in():
    sql = "SELECT COUNT(*) FROM students s WHERE s.city IN ('إسكندرية', 'القاهرة')"
    fixed = repair_values(sql)
    assert "'الإسكندرية'" in fixed
    assert "'القاهرة'" in fixed


def test_correct_sql_is_not_touched():
    sql = "SELECT COUNT(*) FROM students WHERE city = 'الجيزة'"
    assert repair_values(sql) == sql


def test_unknown_value_is_left_alone():
    # we only fix when we are fairly sure, we don't invent a value
    sql = "SELECT COUNT(*) FROM students WHERE city = 'باريس'"
    assert repair_values(sql) == sql


def test_bad_sql_is_returned_as_is():
    assert repair_values("SELEC oops") == "SELEC oops"


def test_unclosed_quote_does_not_crash():
    # real model output on the dev set: a long OR list that got cut off mid-string
    sql = "SELECT name FROM courses WHERE title_ar = 'الكيمياء الكلاس"
    assert repair_values(sql) == sql
