"""
Execution accuracy on Ar-Spider's evaluation set (Ar_dev_spider.json: 1,034 questions, 20 databases
that are NOT in the training set).

Fair setup for every model:
  - prompt = schema only + question (no value hints, no few-shot examples). At test time we
    don't know which values a question needs, and Spider values are English while the questions
    are Arabic, so we can't look them up the way we do for our university database.
  - a random subset of N questions with a fixed seed, so every model sees the same questions.
  - EX = the predicted query returns the same rows as the gold query (order ignored).
    The Ar-Spider paper reports exact match (EM) with the official Spider script, which is a
    different (stricter) metric, so the numbers are not directly comparable.

Usage (on Colab):
  python train/eval_ar_spider.py --ar-spider /content/Ar-Spider --n 300
  python train/eval_ar_spider.py --ar-spider /content/Ar-Spider --n 300 --adapter /content/adapter_msa_2k_v2
  python train/eval_ar_spider.py --ar-spider /content/Ar-Spider --n 0 ...   (all 1,034)
  python train/eval_ar_spider.py --ar-spider ... --questions data/eval/egyptian_eval_50.jsonl --field egyptian
      (our Egyptian rewrites of Ar-Spider evaluation questions; --field msa asks the same questions in MSA)
"""
import argparse
import json
import random
import sqlite3
import sys
import time
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "train"))
import llm  # noqa: E402
from prepare_data import schema_text  # noqa: E402
from prompt_builder import build_prompt  # noqa: E402


def run_rows(db_file, sql, timeout=10):
    conn = sqlite3.connect(f"file:{db_file.as_posix()}?mode=ro", uri=True)
    conn.text_factory = lambda b: b.decode("utf-8", errors="ignore")
    start = time.time()
    conn.set_progress_handler(lambda: time.time() - start > timeout, 10000)
    try:
        rows = conn.execute(sql).fetchall()
    finally:
        conn.close()
    return sorted((tuple(round(v, 2) if isinstance(v, float) else v for v in r) for r in rows), key=repr)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--ar-spider", required=True)
    parser.add_argument("--n", type=int, default=300, help="0 = all 1,034 questions")
    parser.add_argument("--model", default="Qwen/Qwen2.5-Coder-1.5B-Instruct")
    parser.add_argument("--adapter", default=None)
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--out", default=None, help="save predictions as jsonl")
    parser.add_argument("--questions", default=None, help="jsonl with db_id, query and a question field")
    parser.add_argument("--field", default="egyptian", help="which question field of --questions to ask")
    args = parser.parse_args()

    base = Path(args.ar_spider)
    schemas = {d["db_id"]: schema_text(d) for d in json.load(open(base / "tables.json", encoding="utf-8"))}
    if args.questions:
        # same SQL and databases as Ar-Spider's evaluation set, only the wording changes
        rows = [json.loads(line) for line in open(args.questions, encoding="utf-8")]
        dev = [{"db_id": r["db_id"], "query": r["query"], "question": r[args.field]} for r in rows]
    else:
        dev = json.load(open(base / "Ar_dev_spider.json", encoding="utf-8"))
        random.Random(args.seed).shuffle(dev)
        if args.n:
            dev = dev[: args.n]

    llm.load_model(args.model, adapter=args.adapter)
    correct, errors, start, preds = 0, 0, time.time(), []
    for i, ex in enumerate(dev):
        question = unicodedata.normalize("NFKC", ex["question"]).strip()
        prompt = build_prompt(question, examples=[], schema=schemas[ex["db_id"]], hints="")
        sql = llm.extract_sql(llm.generate(prompt))
        db_file = base / "database" / ex["db_id"] / f"{ex['db_id']}.sqlite"
        try:
            ok = run_rows(db_file, sql) == run_rows(db_file, ex["query"])
        except Exception:
            ok, errors = False, errors + 1
        correct += ok
        preds.append({"db_id": ex["db_id"], "question": question, "gold": ex["query"], "pred": sql, "ok": ok})
        if (i + 1) % 50 == 0:
            print(f"  {i + 1}/{len(dev)}  EX so far {correct / (i + 1):.1%}  ({time.time() - start:.0f}s)", flush=True)

    name = args.adapter or args.model
    if args.questions:
        name += f" on {Path(args.questions).name} ({args.field})"
    print(f"RESULT {name}: EX = {correct}/{len(dev)} = {correct / len(dev):.1%}   SQL errors: {errors}")
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            for p in preds:
                f.write(json.dumps(p, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
