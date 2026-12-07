import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "eval"))

from metrics import has_order_by, is_syntax_valid, results_match


def test_order_ignored_by_default():
    assert results_match([(1,), (2,)], [(2,), (1,)])


def test_order_matters_when_asked():
    assert not results_match([(1,), (2,)], [(2,), (1,)], ordered=True)


def test_duplicates_matter():
    assert not results_match([(1,), (1,)], [(1,)])


def test_floats_rounded():
    assert results_match([(2.5800001,)], [(2.58,)])


def test_none_and_text_can_be_sorted():
    assert results_match([(None,), ("a",), (3,)], [(3,), (None,), ("a",)])


def test_different_values():
    assert not results_match([("A",)], [("B",)])


def test_outer_order_by_only():
    assert has_order_by("SELECT full_name FROM students ORDER BY gpa DESC")
    assert not has_order_by("SELECT full_name FROM students WHERE student_id IN "
                            "(SELECT student_id FROM enrollments ORDER BY grade_numeric DESC LIMIT 1)")


def test_is_syntax_valid():
    assert is_syntax_valid("SELECT COUNT(*) FROM students;")
    assert is_syntax_valid("SELECT col FROM no_table")  # syntactically valid even if table is missing
    assert not is_syntax_valid("")
    assert not is_syntax_valid("SELECT FROM WHERE")
    assert not is_syntax_valid("SELECT 1; SELECT 2")
