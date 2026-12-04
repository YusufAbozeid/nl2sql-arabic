"""
Builds the fine-tuning file from Ar-Spider (MSA) and, optionally, our Egyptian drafts.

Each line of the output is one training example in "prompt / completion" form:
  prompt     = built with prompt_builder.build_prompt, i.e. EXACTLY the format we use at
               inference (schema + value hints + similar examples + question + "SQL:")
  completion = the gold SQL
so the model only learns to write the SQL part (the loss is on the completion only).

Why v2 (see docs/EXPERIMENTS.md): the first pilot trained on "schema + question" only.
The model learned to translate Arabic names to English (Ar-Spider values are English),
to write Spider's "double quoted" strings, and it never saw the hints/examples we use
at inference. v2 fixes all three:
  1. value hints: real values of the columns the question filters on, read from the
     Spider .sqlite files, shuffled with other values of that column -> the model learns
     to COPY a value from the hints, not to translate it
  2. strings in the gold SQL use 'single quotes'
  3. 0-3 similar examples from the same database, like load_similar_examples at inference

Usage (on Colab):
  python train/prepare_data.py --ar-spider /content/Ar-Spider --out /content/train.jsonl --limit 2000
  python train/prepare_data.py --ar-spider /content/Ar-Spider --out /content/train.jsonl --egyptian --university

--university adds data/train_university.jsonl (questions on OUR database, made by
data/generation/make_train_university.py, kept apart from dev/test). Their prompt uses
our schema + the same value hints as inference, and similar examples from that same file.
"""
import argparse
import json
import random
import re
import sqlite3
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

import sqlglot
from sqlglot import exp

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from llm import SYSTEM_PROMPT  # noqa: E402  same system prompt as inference
from prompt_builder import build_prompt, load_schema, load_value_hints, similarity  # noqa: E402  same prompt format as inference


def schema_text(db):
    # turn one tables.json entry into CREATE TABLE lines, like data/schema.sql
    tables = db["table_names_original"]
    columns = {i: [] for i in range(len(tables))}
    for col_idx, (table_idx, name) in enumerate(db["column_names_original"]):
        if table_idx < 0:
            continue  # the "*" column
        col_type = db["column_types"][col_idx].upper()
        pk = " PRIMARY KEY" if col_idx in db["primary_keys"] else ""
        columns[table_idx].append(f"{name} {col_type}{pk}")
    for src, dst in db["foreign_keys"]:
        s_table, s_col = db["column_names_original"][src]
        d_table, d_col = db["column_names_original"][dst]
        columns[s_table].append(f"FOREIGN KEY ({s_col}) REFERENCES {tables[d_table]}({d_col})")
    return "\n".join(f"CREATE TABLE {t} ({', '.join(columns[i])});" for i, t in enumerate(tables))


def single_quotes(sql):
    # Spider writes strings as "text". SQLite (and our pipeline) use 'text'.
    sql = " ".join(sql.split())
    return re.sub(r'"([^"\']*)"', r"'\1'", sql)


def column_values(db_file, column, limit=12):
    # a few real values of a column (in any table that has it), for the hint line
    conn = sqlite3.connect(f"file:{db_file.as_posix()}?mode=ro", uri=True)
    conn.text_factory = lambda b: b.decode("utf-8", errors="ignore")
    values = []
    tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")]
    for t in tables:
        cols = [r[1] for r in conn.execute(f"PRAGMA table_info('{t}')")]
        match = [c for c in cols if c.lower() == column.lower()]
        if match:
            try:
                rows = conn.execute(f'SELECT DISTINCT "{match[0]}" FROM "{t}" '
                                    f'WHERE "{match[0]}" IS NOT NULL LIMIT 200').fetchall()
                values += [str(r[0]) for r in rows if isinstance(r[0], str) and 0 < len(r[0]) <= 40]
            except sqlite3.Error:
                pass
    conn.close()
    return values


def value_hints(sql, db_file, rng):
    # one hint line per column that the gold SQL compares with a string
    try:
        tree = sqlglot.parse_one(sql, read="sqlite")
    except sqlglot.errors.SqlglotError:
        return ""
    lines = []
    for node in tree.find_all(exp.EQ, exp.In, exp.NEQ):
        parts = list(node.iter_expressions())
        cols = [p for p in parts if isinstance(p, exp.Column)]
        lits = [p.this for p in parts if isinstance(p, exp.Literal) and p.is_string]
        if len(cols) != 1 or not lits:
            continue
        others = [v for v in column_values(db_file, cols[0].name) if v not in lits]
        rng.shuffle(others)
        shown = lits + others[:8]
        rng.shuffle(shown)
        lines.append(f"Values of {cols[0].name} (use exactly): " + ", ".join(shown))
    if not lines:
        # at inference we ALWAYS send hints, even when the question needs none.
        # so here we add a random (unneeded) value line: the model learns to use hints only when relevant
        conn = sqlite3.connect(f"file:{db_file.as_posix()}?mode=ro", uri=True)
        text_cols = []
        for (t,) in conn.execute("SELECT name FROM sqlite_master WHERE type='table'"):
            text_cols += [r[1] for r in conn.execute(f"PRAGMA table_info('{t}')") if "char" in r[2].lower() or "text" in r[2].lower()]
        conn.close()
        if text_cols:
            col = rng.choice(text_cols)
            vals = column_values(db_file, col)[:8]
            if vals:
                lines.append(f"Values of {col} (use exactly): " + ", ".join(vals))
    return "\n".join(dict.fromkeys(lines))  # drop duplicate lines, keep order


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--ar-spider", required=True, help="folder with Ar_train_spider.json, tables.json, database/")
    parser.add_argument("--out", required=True)
    parser.add_argument("--limit", type=int, default=0, help="only use N MSA questions (0 = all)")
    parser.add_argument("--egyptian", action="store_true", help="add data/egyptian/sources.jsonl")
    parser.add_argument("--reviewed-only", action="store_true", help="only Egyptian rows with reviewed_by set")
    parser.add_argument("--university", action="store_true", help="add data/train_university.jsonl (our database)")
    parser.add_argument("--max-chars", type=int, default=4500, help="skip prompts longer than this (they would be cut)")
    parser.add_argument("--seed", type=int, default=2026)
    args = parser.parse_args()

    base = Path(args.ar_spider)
    schemas = {d["db_id"]: schema_text(d) for d in json.load(open(base / "tables.json", encoding="utf-8"))}
    train = json.load(open(base / "Ar_train_spider.json", encoding="utf-8"))
    rng = random.Random(args.seed)

    # (question, sql, db_id) for every training item
    items = [(unicodedata.normalize("NFKC", ex["question"]).strip(), single_quotes(ex["query"]), ex["db_id"])
             for ex in train]
    pool_by_db = defaultdict(list)  # few-shot examples come from the same database
    for q, s, db in items:
        pool_by_db[db].append((q, s))

    rng.shuffle(items)
    if args.limit:
        items = items[: args.limit]
    n_msa = len(items)

    if args.egyptian:
        for line in open(ROOT / "data" / "egyptian" / "sources.jsonl", encoding="utf-8"):
            r = json.loads(line)
            if r["egyptian"] and (r["reviewed_by"] or not args.reviewed_only):
                items.append((r["egyptian"], single_quotes(r["query"]), r["db_id"]))
    n_egy = len(items) - n_msa

    # our database is not a Spider folder, so its schema and hints are set by hand
    schemas["university"] = load_schema()
    if args.university:
        for line in open(ROOT / "data" / "train_university.jsonl", encoding="utf-8"):
            r = json.loads(line)
            items.append((r["question"], r["sql"], "university"))
            pool_by_db["university"].append((r["question"], r["sql"]))
    n_uni = len(items) - n_msa - n_egy
    uni_hints = load_value_hints()

    rows, skipped = [], 0
    for question, sql, db in items:
        k = rng.choice([0, 1, 2, 3])  # sometimes no examples, so both cases are learned
        pool = [(q, s) for q, s in pool_by_db[db] if s != sql]
        pool.sort(key=lambda e: similarity(question, e[0]), reverse=True)
        examples = pool[:k]
        if db == "university":
            hints = uni_hints  # exactly what inference sends
        else:
            hints = value_hints(sql, base / "database" / db / f"{db}.sqlite", rng)
        user = build_prompt(question, examples=examples, schema=schemas[db], hints=hints)
        # our schema has Arabic comments, so its prompt is ~4,800 chars; it always fits in --max-length 2048 tokens
        if db != "university" and len(user) > args.max_chars:
            skipped += 1
            continue
        rows.append({
            "prompt": [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user}],
            "completion": [{"role": "assistant", "content": sql}],
        })

    rng.shuffle(rows)
    with open(args.out, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"wrote {len(rows)} examples ({n_msa} MSA + {n_egy} Egyptian + {n_uni} university, {skipped} skipped as too long) -> {args.out}")


if __name__ == "__main__":
    main()
