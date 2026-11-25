import sqlite3
import time
from pathlib import Path

# the database is in data/ next to src/
DB_PATH = Path(__file__).resolve().parent.parent / "data" / "university.db"


def get_connection():
    # mode=ro opens the file read-only, so DELETE / UPDATE / DROP will fail
    uri = "file:" + DB_PATH.as_posix() + "?mode=ro"
    return sqlite3.connect(uri, uri=True)


def run_query(sql, timeout=5):
    conn = get_connection()
    start = time.time()

    # sqlite calls this every 1000 steps while the query runs.
    # if it returns True, sqlite stops the query.
    def too_slow():
        return time.time() - start > timeout

    conn.set_progress_handler(too_slow, 1000)

    try:
        cursor = conn.execute(sql)
        rows = cursor.fetchall()
        columns = [col[0] for col in cursor.description]
        return {"ok": True, "columns": columns, "rows": rows}
    except sqlite3.Error as e:
        if str(e) == "interrupted":
            return {"ok": False, "error": f"query took more than {timeout} seconds"}
        return {"ok": False, "error": str(e)}
    finally:
        conn.close()


if __name__ == "__main__":
    print(run_query("SELECT COUNT(*) FROM students"))
    print(run_query("DELETE FROM students"))
