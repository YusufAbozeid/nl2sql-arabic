"""
Data-generation tool (NOT part of the graded project code).

Picks 1,500 questions from Ar-Spider TRAIN to be rewritten in Egyptian Arabic.
- Only TRAIN (never Ar-Spider dev), so the Egyptian training data can't leak into evaluation.
- Spread over all 146 training databases (round-robin), so the model learns the dialect,
  not a few topics.
- One question per distinct SQL query (Spider often has 2 phrasings of the same query).
- Questions are NFKC-normalized: 402 Ar-Spider train questions are stored in Arabic
  "presentation forms" (e.g. U+FEDF instead of U+0644), which NFKC maps back to normal letters.

Output: data/egyptian/sources.jsonl  (one line per question, "egyptian" left empty)
Usage:  python data/generation/select_egyptian_sources.py
"""
import json
import random
import unicodedata
from collections import defaultdict
from pathlib import Path

SEED = 2026
TOTAL = 1500
ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "external" / "ar_spider" / "Ar-Spider" / "Ar_train_spider.json"
OUT = ROOT / "egyptian" / "sources.jsonl"


def main():
    rng = random.Random(SEED)
    train = json.load(open(SRC, encoding="utf-8"))

    by_db = defaultdict(list)
    seen_queries = set()
    for idx, ex in enumerate(train):
        key = (ex["db_id"], " ".join(ex["query"].lower().split()))
        if key in seen_queries:
            continue
        seen_queries.add(key)
        by_db[ex["db_id"]].append(idx)

    dbs = sorted(by_db)
    for db in dbs:
        rng.shuffle(by_db[db])
    rng.shuffle(dbs)

    picked = []
    round_no = 0
    while len(picked) < TOTAL:
        added = False
        for db in dbs:
            if round_no < len(by_db[db]) and len(picked) < TOTAL:
                picked.append(by_db[db][round_no])
                added = True
        if not added:
            break
        round_no += 1

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8") as f:
        for n, idx in enumerate(sorted(picked), start=1):
            ex = train[idx]
            rec = {
                "id": f"eg{n:04d}",
                "ar_spider_index": idx,
                "db_id": ex["db_id"],
                "msa": unicodedata.normalize("NFKC", ex["question"]).strip(),
                "query": ex["query"],
                "egyptian": "",
                "reviewed_by": "",
            }
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    print(f"picked {len(picked)} from {len(dbs)} databases "
          f"({len(seen_queries)} distinct queries available) -> {OUT}")


if __name__ == "__main__":
    main()
