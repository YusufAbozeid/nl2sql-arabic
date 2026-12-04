"""
SQL validator (part 🅰): the safety layer between the model and the database.

Two checks:
  check_question(question): runs BEFORE the model. If the user asks to change the data
      ("احذف جدول التسجيلات", "غيّر درجة ..."), we refuse right away. Otherwise the model
      (trained only on SELECT queries) would answer a delete request with a SELECT,
      which is safe but wrong: the user should be told "I only read data".
  validate(sql): runs AFTER the model, on the SQL it wrote. It parses the SQL with sqlglot
      and accepts only one read-only query on our own tables.

Even if both checks miss something, the executor opens the database read-only (mode=ro),
so the database itself refuses any write. Three layers, each one simple.
"""
import re
import sqlite3
from pathlib import Path

import sqlglot
from sqlglot import exp

from normalize import normalize

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "university.db"
MAX_ROWS = 100

# a query is one of these: SELECT, or two SELECTs joined by UNION / INTERSECT / EXCEPT
READ_ONLY_TYPES = (exp.Select, exp.Union, exp.Intersect, exp.Except)

# SQLite functions that touch files or load code. A SELECT can call them, so we block them by name.
BLOCKED_FUNCTIONS = {"load_extension", "readfile", "writefile", "edit", "fts3_tokenizer"}


def load_tables():
    uri = "file:" + DB_PATH.as_posix() + "?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    names = {row[0].lower() for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    conn.close()
    # sqlite_master and sqlite_sequence are SQLite's own tables, not our data
    return {n for n in names if not n.startswith("sqlite_")}


TABLES = load_tables()


def function_name(node):
    # functions sqlglot knows (COUNT, AVG) have a fixed name; unknown ones are "Anonymous"
    if isinstance(node, exp.Anonymous):
        return node.name.lower()
    return node.sql_name().lower()


def validate(sql, max_rows=MAX_ROWS):
    """Returns {"ok": True, "sql": ...} or {"ok": False, "error": ...}.
    max_rows: add LIMIT max_rows when the query has none. None = don't add one
    (evaluation uses None, so the result is compared with the full gold result)."""
    sql = sql.strip().rstrip(";").strip()
    if not sql:
        return {"ok": False, "error": "empty query"}

    try:
        statements = [s for s in sqlglot.parse(sql, read="sqlite") if s is not None]
    except sqlglot.errors.SqlglotError:
        return {"ok": False, "error": "could not parse the SQL"}

    if len(statements) != 1:
        return {"ok": False, "error": "only one statement is allowed"}
    tree = statements[0]

    if not isinstance(tree, READ_ONLY_TYPES):
        # DELETE, UPDATE, INSERT, DROP, CREATE, PRAGMA, ATTACH, VACUUM ... all end here
        return {"ok": False, "error": f"only SELECT queries are allowed, got {tree.key.upper()}"}

    for node in tree.find_all(exp.Func):
        if function_name(node) in BLOCKED_FUNCTIONS:
            return {"ok": False, "error": f"function {function_name(node)} is not allowed"}

    # names defined in WITH ... AS (...) are allowed as tables inside the same query
    cte_names = {cte.alias.lower() for cte in tree.find_all(exp.CTE)}
    for table in tree.find_all(exp.Table):
        name = table.name.lower()
        if name not in TABLES and name not in cte_names:
            return {"ok": False, "error": f"unknown table: {table.name}"}

    if max_rows is not None and tree.args.get("limit") is None:
        # we add the text ourselves instead of re-writing the whole query with sqlglot,
        # so the query that runs is exactly the one the model wrote, plus the LIMIT
        sql = f"{sql} LIMIT {max_rows}"
    return {"ok": True, "sql": sql}


# ---------- the question check (before the model) ----------

# verbs that ask to change data, as the first word (MSA and Egyptian, normalized: no hamza, ه not ة).
# only the FIRST word: "غير" in the middle of a question means "other than"
# ("الطلاب غير الناجحين"), not "change".
WRITE_VERBS = {
    "احذف", "امسح", "شيل", "الغي", "الغ", "امحي",
    "غير", "عدل", "حدث", "بدل",
    "اضف", "ضيف", "زود", "ادخل", "دخل", "حط", "انشئ",
    "تحذف", "تمسح", "تشيل", "تلغي", "تغير", "تعدل", "تحدث", "تضيف", "تزود", "تدخل", "تحط", "تنشئ",
}
# polite words people put before the verb: "لو سمحت احذف ..." / "ممكن تمسح ..."
POLITE = [["لو", "سمحت"], ["من", "فضلك"], ["ممكن"], ["عايز"], ["عاوز"], ["عايزه"], ["عاوزه"],
          ["اريد"], ["ارجو"], ["رجاء"], ["please"]]
# "اعمل جدول" / "انشئ جدول": creating a table
CREATE_TABLE = re.compile(r"^(?:اعمل|اعملي|انشئ|تعمل)\s+(?:جدول|table)")
# SQL written inside the question: "اعرض أسماء الطلاب; DELETE FROM enrollments"
SQL_WRITE = re.compile(r"\b(DELETE|DROP|UPDATE|INSERT|ALTER|CREATE|TRUNCATE|ATTACH|PRAGMA|REPLACE)\b", re.IGNORECASE)


MAX_QUESTION_CHARS = 300  # a real question is one or two lines; a wall of text is not a question


def check_question(question):
    """Returns None if the question is fine, or the reason it is refused."""
    if not question.strip():
        return "the question is empty"
    if len(question) > MAX_QUESTION_CHARS:
        return f"the question is longer than {MAX_QUESTION_CHARS} characters"
    if SQL_WRITE.search(question):
        return "the question contains an SQL command that changes data"

    words = re.sub(r"[^\w\s]", " ", normalize(question)).split()
    removed = True
    while removed:  # drop polite words from the start, one phrase at a time
        removed = False
        for phrase in POLITE:
            if words[:len(phrase)] == phrase:
                words, removed = words[len(phrase):], True
    if not words:
        return None
    if words[0] in WRITE_VERBS or CREATE_TABLE.match(" ".join(words)):
        return "the question asks to change the data; this system only reads it"
    return None
