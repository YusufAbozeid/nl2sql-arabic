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
