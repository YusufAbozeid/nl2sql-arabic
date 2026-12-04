import sys
from pathlib import Path

# so we can import executor from src/
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from executor import run_query


def test_select_works():
    result = run_query("SELECT COUNT(*) FROM students")
    assert result["ok"] == True
    assert result["rows"] == [(500,)]


def test_delete_is_blocked():
    result = run_query("DELETE FROM students")
    assert result["ok"] == False
    # make sure nothing was deleted
    assert run_query("SELECT COUNT(*) FROM students")["rows"] == [(500,)]


def test_wrong_table_gives_error():
    result = run_query("SELECT * FROM table_mesh_mawgood")
    assert result["ok"] == False
    assert "no such table" in result["error"]


def test_slow_query_is_stopped():
    # this query never ends (it keeps counting forever)
    forever = """
        WITH RECURSIVE numbers(x) AS (
            SELECT 1 UNION ALL SELECT x + 1 FROM numbers
        )
        SELECT COUNT(*) FROM numbers
    """
    result = run_query(forever, timeout=1)
    assert result["ok"] == False
    assert "seconds" in result["error"]


def test_authorizer_blocks_attach_and_pragma():
    assert run_query("ATTACH DATABASE ':memory:' AS other")["ok"] is False
    assert run_query("PRAGMA table_info(students)")["ok"] is False


def test_authorizer_allows_cte_and_functions():
    out = run_query("WITH RECURSIVE n(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM n WHERE x < 3) SELECT COUNT(*), MAX(x) FROM n")
    assert out["ok"] and out["rows"] == [(3, 3)]
