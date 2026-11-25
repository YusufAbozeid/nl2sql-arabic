import difflib
import re
import sqlite3
from pathlib import Path

import sqlglot
from sqlglot import exp

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "university.db"


def normalize(text):
    # same idea as the Arabic normalizer: unify letters that people write in different ways
    text = re.sub("[ً-ْـ]", "", text)  # diacritics + tatweel
    text = re.sub("[أإآ]", "ا", text)
    text = text.replace("ة", "ه").replace("ى", "ي")
    # drop "ال" at the start of every word, so "جيزة" and "الجيزة" give the same key
    words = [w[2:] if w.startswith("ال") and len(w) > 3 else w for w in text.split()]
    return " ".join(words)


def load_text_values():
    # {column_name: {normalized_value: real_value}} for every TEXT column in the database
    uri = "file:" + DB_PATH.as_posix() + "?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    values = {}
    tables = [row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")]
    for table in tables:
        for col in conn.execute(f"PRAGMA table_info({table})"):
            name, col_type = col[1], col[2]
            if col_type.upper() != "TEXT":
                continue
            for (value,) in conn.execute(f"SELECT DISTINCT {name} FROM {table} WHERE {name} IS NOT NULL"):
                values.setdefault(name.lower(), {})[normalize(value)] = value
    conn.close()
    return values


VALUES = None


def fix_value(column, literal):
    # returns the real value from the database, or None if we are not sure
    known = VALUES.get(column.lower())
    if not known or literal in known.values():
        return None
    key = normalize(literal)
    if key in known:
        return known[key]
    close = difflib.get_close_matches(key, list(known), n=1, cutoff=0.85)
    if close:
        return known[close[0]]
    return None


def repair_values(sql):
    # the model often writes 'جيزة' instead of 'الجيزة'. we look at every
    # column = 'text' (and column IN ('text', ...)) and, if the text is not in
    # that column, we replace it with the closest real value.
    global VALUES
    if VALUES is None:
        VALUES = load_text_values()

    try:
        tree = sqlglot.parse_one(sql, read="sqlite")
    except sqlglot.errors.SqlglotError:
        # covers both parse errors and tokenizer errors (e.g. a quote that never closes)
        return sql

    changed = False
    for node in tree.find_all(exp.EQ, exp.In):
        parts = list(node.iter_expressions())
        columns = [p for p in parts if isinstance(p, exp.Column)]
        if len(columns) != 1:
            continue
        for lit in parts:
            if isinstance(lit, exp.Literal) and lit.is_string:
                new = fix_value(columns[0].name, lit.this)
                if new is not None:
                    lit.replace(exp.Literal.string(new))
                    changed = True

    return tree.sql(dialect="sqlite") if changed else sql
