"""
Builds the fine-tuning file from Ar-Spider (MSA) and, optionally, our Egyptian drafts.

Each line of the output is one training example in "prompt / completion" form:
  prompt     = the same user message our pipeline sends at inference time
               ("Database schema: ... Question: ... SQL:")
  completion = the gold SQL
so the model only learns to write the SQL part (the loss is on the completion only).

Usage (on Colab):
  python train/prepare_data.py --ar-spider /content/Ar-Spider --out /content/train.jsonl --limit 2000
  python train/prepare_data.py --ar-spider /content/Ar-Spider --out /content/train.jsonl --egyptian
"""
import argparse
import json
import random
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from llm import SYSTEM_PROMPT  # noqa: E402  same system prompt as inference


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


def example(schema, question, sql):
    question = unicodedata.normalize("NFKC", question).strip()  # fixes Arabic presentation forms
    user = "Database schema:\n" + schema + "\n\nQuestion: " + question + "\nSQL:"
    return {
        "prompt": [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user}],
        "completion": [{"role": "assistant", "content": " ".join(sql.split())}],
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--ar-spider", required=True, help="folder with Ar_train_spider.json and tables.json")
    parser.add_argument("--out", required=True)
    parser.add_argument("--limit", type=int, default=0, help="only use N MSA questions (0 = all)")
    parser.add_argument("--egyptian", action="store_true", help="add data/egyptian/sources.jsonl")
    parser.add_argument("--reviewed-only", action="store_true", help="only Egyptian rows with reviewed_by set")
    parser.add_argument("--seed", type=int, default=2026)
    args = parser.parse_args()

    base = Path(args.ar_spider)
    dbs = {d["db_id"]: schema_text(d) for d in json.load(open(base / "tables.json", encoding="utf-8"))}
    train = json.load(open(base / "Ar_train_spider.json", encoding="utf-8"))

    rng = random.Random(args.seed)
    rng.shuffle(train)
    if args.limit:
        train = train[: args.limit]
    rows = [example(dbs[ex["db_id"]], ex["question"], ex["query"]) for ex in train]
    n_msa = len(rows)

    n_egy = 0
    if args.egyptian:
        for line in open(ROOT / "data" / "egyptian" / "sources.jsonl", encoding="utf-8"):
            r = json.loads(line)
            if not r["egyptian"] or (args.reviewed_only and not r["reviewed_by"]):
                continue
            rows.append(example(dbs[r["db_id"]], r["egyptian"], r["query"]))
            n_egy += 1

    rng.shuffle(rows)
    with open(args.out, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"wrote {len(rows)} examples ({n_msa} MSA + {n_egy} Egyptian) -> {args.out}")


if __name__ == "__main__":
    main()
