"""
Exact-match (EM) score for Ar-Spider predictions, using the OFFICIAL Spider evaluator,
so our number can be compared with the Ar-Spider paper (which reports EM).

EM vs EX (what eval_ar_spider.py reports):
  - EX: the predicted query returns the same rows as the gold query.
  - EM: the predicted query has the same SQL structure as the gold query: the same
    SELECT columns, tables, WHERE conditions, GROUP BY, ORDER BY and so on, each compared
    as a set. Values are ignored (the official default). A correct query written another
    way (a JOIN instead of a sub-query, for example) is an EM miss even though EX counts it.

We do not re-implement the metric. We only convert our predictions file into the two text
files the official script expects, then run it:
  gold.txt : one line per question, "gold_sql<TAB>db_id"
  pred.txt : one line per question, "pred_sql", in the same order

The official evaluator (evaluation.py + process_sql.py) comes from
https://github.com/taoyds/test-suite-sql-eval and needs nltk.

Usage:
  python train/eval_em.py --preds results/ars_full_3b.jsonl \
      --ar-spider data/external/ar_spider/Ar-Spider --evaluator path/to/test-suite-sql-eval
"""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path


def one_line(sql):
    # The evaluator reads one query per line, splits on TAB, and treats an empty line
    # as the end of a conversation, so newlines/tabs must go and an empty prediction
    # becomes a query that simply fails to match.
    sql = " ".join(sql.replace("\t", " ").split())
    return sql or "SELECT"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--preds", required=True, help="jsonl written by eval_ar_spider.py --out")
    parser.add_argument("--ar-spider", required=True)
    parser.add_argument("--evaluator", required=True, help="folder with the official evaluation.py")
    args = parser.parse_args()

    preds = [json.loads(line) for line in open(args.preds, encoding="utf-8")]
    out = Path(args.preds).with_suffix("")
    gold_file, pred_file = Path(f"{out}_gold.txt"), Path(f"{out}_pred.txt")
    gold_file.write_text("".join(f"{one_line(p['gold'])}\t{p['db_id']}\n" for p in preds), encoding="utf-8")
    pred_file.write_text("".join(f"{one_line(p['pred'])}\n" for p in preds), encoding="utf-8")

    base = Path(args.ar_spider)
    result = subprocess.run(
        [sys.executable, "evaluation.py", "--gold", str(gold_file.resolve()), "--pred", str(pred_file.resolve()),
         "--db", str((base / "database").resolve()), "--table", str((base / "tables.json").resolve()),
         "--etype", "match"],
        cwd=args.evaluator, capture_output=True, text=True, encoding="utf-8",
        # the evaluator opens files without an encoding; on Windows that is not UTF-8 and
        # Arabic values in the predictions crash it, so force UTF-8 mode
        env={**os.environ, "PYTHONUTF8": "1"},
    )
    if result.returncode != 0:
        print(result.stdout, result.stderr)
        sys.exit(result.returncode)

    # Before the score table, the evaluator prints every mismatched pred/gold pair (long), so we
    # print only the table. Its columns are: easy, medium, hard, extra, all.
    lines = result.stdout.splitlines()
    start = max(i for i, line in enumerate(lines) if line.split()[:1] == ["easy"])
    print("\n".join(lines[start:]))
    row = next(line for line in lines if line.strip().startswith("exact match"))
    easy, medium, hard, extra, total = (float(x) for x in row.split()[-5:])
    print(f"RESULT {args.preds}: EM = {total:.1%}  (easy {easy:.0%}, medium {medium:.0%}, "
          f"hard {hard:.0%}, extra {extra:.0%})  n = {len(preds)}")


if __name__ == "__main__":
    main()
