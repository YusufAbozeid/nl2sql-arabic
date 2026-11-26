"""
Execution accuracy on OUR dev split (97 answerable questions, university.db).
Same pipeline as the notebook experiments in docs/EXPERIMENTS.md:
  prompt = schema + value hints + k similar dev examples (never the question's own group)
  -> model -> extract_sql -> value repair -> run on the database -> compare rows with gold.
The test split is NOT used here.

Usage (on Colab):
  python train/eval_dev.py --model Qwen/Qwen2.5-Coder-3B-Instruct --k 3
  python train/eval_dev.py --model Qwen/Qwen2.5-Coder-3B-Instruct --k 3 --adapter /content/adapter_full_3b
"""
import argparse
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import llm  # noqa: E402
from prompt_builder import build_prompt, load_similar_examples  # noqa: E402
from value_repair import repair_values  # noqa: E402

DB = f"file:{(ROOT / 'data' / 'university.db').as_posix()}?mode=ro"


def run_rows(conn, sql):
    rows = conn.execute(sql).fetchall()
    return sorted((tuple(round(v, 2) if isinstance(v, float) else v for v in r) for r in rows), key=repr)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="Qwen/Qwen2.5-Coder-3B-Instruct")
    parser.add_argument("--adapter", default=None)
    parser.add_argument("--k", type=int, default=3, help="number of similar examples")
    parser.add_argument("--out", default=None)
    args = parser.parse_args()

    questions = [json.loads(line) for line in open(ROOT / "data" / "questions.jsonl", encoding="utf-8")]
    dev = [q for q in questions if q["split"] == "dev" and q["category"] == "answerable"]

    llm.load_model(args.model, adapter=args.adapter)
    conn = sqlite3.connect(DB, uri=True)
    score = {"msa": [0, 0], "egyptian": [0, 0]}
    errors, preds = 0, []
    for q in dev:
        examples = load_similar_examples(q["question"], args.k, exclude_group=q["group_id"])
        sql = repair_values(llm.extract_sql(llm.generate(build_prompt(q["question"], examples))))
        try:
            ok = run_rows(conn, sql) == run_rows(conn, q["gold_sql"])
        except sqlite3.Error:
            ok, errors = False, errors + 1
        score[q["dialect"]][0] += ok
        score[q["dialect"]][1] += 1
        preds.append({"id": q["id"], "question": q["question"], "gold": q["gold_sql"], "pred": sql, "ok": ok})

    total = sum(s[0] for s in score.values())
    parts = "  ".join(f"{d} {c}/{n} = {c / n:.0%}" for d, (c, n) in score.items())
    print(f"RESULT {args.adapter or args.model} k={args.k}: EX = {total}/{len(dev)} = {total / len(dev):.1%}  ({parts})  SQL errors: {errors}")
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            for p in preds:
                f.write(json.dumps(p, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
