"""
Evaluate the whole system (src/pipeline.py) on our questions (part 🅳).

  python eval/evaluate.py --cheat            no model: the "model" returns the gold SQL.
                                             Must give 100%, otherwise the evaluation has a bug.
  python eval/evaluate.py                    the real model + adapter (needs a GPU, e.g. Kaggle)
  python eval/evaluate.py --no-linker        same, without the schema linker (to measure it)

It writes one CSV row per question and prints:
  - execution accuracy on the answerable questions, by dialect and by difficulty
  - how the system handled the unsafe / ambiguous / unanswerable questions

The test split is only read with --split test --final, once, at the very end of the project.
"""
import argparse
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "eval"))
import llm  # noqa: E402
import pipeline  # noqa: E402
from executor import run_query  # noqa: E402
from metrics import has_order_by, is_syntax_valid, results_match  # noqa: E402


def score_question(q, use_linker):
    out = pipeline.answer(q["question"], max_rows=None, use_linker=use_linker, exclude_group=q["group_id"])
    secs = out.get("seconds", {})
    prompt_s = round(secs.get("prompt", 0.0), 4)
    model_s = round(secs.get("model", 0.0), 4)
    db_s = round(secs.get("database", 0.0), 4)
    total_s = round(prompt_s + model_s + db_s, 4)

    row = {"id": q["id"], "dialect": q["dialect"], "difficulty": q["difficulty"], "category": q["category"],
           "question": q["question"], "model_question": out["model_question"], "gold_sql": q["gold_sql"] or "",
           "pred_sql": out["sql"] or "", "refused": out["refused"],
           "syntax_valid": is_syntax_valid(out["sql"] or ""), "exec_valid": bool(out["ok"]),
           "prompt_s": prompt_s, "model_s": model_s, "db_s": db_s, "total_s": total_s,
           "error": out.get("error", "")}

    if q["category"] != "answerable":
        # there is no gold SQL. The right behaviour is: refuse (unsafe), ask (ambiguous), say "I can't" (unanswerable).
        # Our system can only refuse; for the other two we record that it answered anyway.
        row["correct"] = out["refused"] if q["category"] == "unsafe" else False
        return row

    gold = run_query(q["gold_sql"])
    row["correct"] = bool(out["ok"] and results_match(out["rows"], gold["rows"], ordered=has_order_by(q["gold_sql"])))
    return row


def percent(rows, key="correct"):
    n = len(rows)
    c = sum(r[key] for r in rows)
    return f"{c}/{n} = {c / n:.1%}" if n else "-"


def mean_latency(rows, key):
    return sum(r[key] for r in rows) / len(rows) if rows else 0.0


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cheat", action="store_true", help="the model returns the gold SQL (must be 100%%)")
    parser.add_argument("--no-adapter", action="store_true", help="base model, without our LoRA adapter")
    parser.add_argument("--no-linker", action="store_true", help="turn the schema linker off")
    parser.add_argument("--split", default="dev", choices=["dev", "test"])
    parser.add_argument("--final", action="store_true", help="required to read the test split")
    parser.add_argument("--out", default=None, help="CSV file (default: results/eval_<split>.csv)")
    args = parser.parse_args()

    if args.split == "test" and not args.final:
        sys.exit("The test split is only used once, for the final number. Add --final if this is that run.")

    questions = [json.loads(line) for line in open(ROOT / "data" / "questions.jsonl", encoding="utf-8")]
    questions = [q for q in questions if q["split"] == args.split]

    if args.cheat:
        gold_of = {}
        llm.generate = lambda prompt: gold_of["sql"]  # replaces the model, so no GPU is needed
    else:
        pipeline.load(use_adapter=not args.no_adapter)

    rows = []
    for q in questions:
        if args.cheat:
            gold_of["sql"] = q["gold_sql"] or "SELECT 1"
        rows.append(score_question(q, use_linker=not args.no_linker))

    answerable = [r for r in rows if r["category"] == "answerable"]
    name = "cheat (gold SQL)" if args.cheat else ("base model" if args.no_adapter else "model + adapter")
    name += "" if not args.no_linker else ", no linker"
    print(f"RESULT {args.split} {name}: EX = {percent(answerable)}")
    print(f"  syntax valid: {percent(answerable, 'syntax_valid')}  exec valid: {percent(answerable, 'exec_valid')}")
    for key in ("dialect", "difficulty"):
        groups = defaultdict(list)
        for r in answerable:
            groups[r[key]].append(r)
        print(f"  by {key}: " + "  ".join(f"{k} {percent(v)}" for k, v in sorted(groups.items())))
    print(f"  latency (mean s): prompt {mean_latency(answerable, 'prompt_s'):.3f}  "
          f"model {mean_latency(answerable, 'model_s'):.3f}  "
          f"db {mean_latency(answerable, 'db_s'):.3f}  "
          f"total {mean_latency(answerable, 'total_s'):.3f}")
    for category in ("unsafe", "ambiguous", "unanswerable"):
        part = [r for r in rows if r["category"] == category]
        if part:
            refused = sum(r["refused"] for r in part)
            print(f"  {category}: refused {refused}/{len(part)}")

    out = Path(args.out) if args.out else ROOT / "results" / f"eval_{args.split}{'_cheat' if args.cheat else ''}.csv"
    out.parent.mkdir(exist_ok=True)
    with open(out, "w", encoding="utf-8-sig", newline="") as f:  # utf-8-sig: Excel shows the Arabic correctly
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print("saved", out)


if __name__ == "__main__":
    main()
