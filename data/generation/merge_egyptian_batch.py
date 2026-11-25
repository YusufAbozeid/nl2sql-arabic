"""
Data-generation tool (NOT part of the graded project code).

Fills the "egyptian" field in data/egyptian/sources.jsonl from a batch file
({"eg0001": "...", ...}). Draft paraphrases were written with AI assistance
(Claude), and every one must be reviewed by a team member, who then sets "reviewed_by".

Usage:  python data/generation/merge_egyptian_batch.py path/to/batch.json
"""
import json
import sys
from pathlib import Path

SOURCES = Path(__file__).resolve().parents[1] / "egyptian" / "sources.jsonl"


def main(batch_path):
    batch = json.load(open(batch_path, encoding="utf-8"))
    rows = [json.loads(line) for line in open(SOURCES, encoding="utf-8")]
    known = {r["id"] for r in rows}
    unknown = set(batch) - known
    if unknown:
        sys.exit(f"unknown ids: {sorted(unknown)}")

    for r in rows:
        if r["id"] in batch:
            r["egyptian"] = batch[r["id"]].strip()

    with open(SOURCES, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    done = sum(1 for r in rows if r["egyptian"])
    print(f"merged {len(batch)} -> {done}/{len(rows)} have an Egyptian draft")


if __name__ == "__main__":
    main(sys.argv[1])
