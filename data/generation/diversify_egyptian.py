"""
Data-generation tool (NOT part of the graded project code).

The drafts start with "هاتلي" in about 27% of questions. If one opener dominates,
the model learns that phrase instead of the dialect. This swaps about half of the
"هاتلي ..." openers for other common Egyptian request verbs, with a fixed seed.
It only touches the first word, so the meaning stays the same.

Usage:  python data/generation/diversify_egyptian.py
"""
import json
import random
from pathlib import Path

SEED = 2026
SOURCES = Path(__file__).resolve().parents[1] / "egyptian" / "sources.jsonl"
ALTERNATIVES = ["وريني", "طلّعلي", "عايز أعرف", "اعرضلي", "قولّي"]


def main():
    rng = random.Random(SEED)
    rows = [json.loads(line) for line in open(SOURCES, encoding="utf-8")]
    changed = 0
    for r in rows:
        if r["egyptian"].startswith("هاتلي ") and rng.random() < 0.5:
            r["egyptian"] = rng.choice(ALTERNATIVES) + r["egyptian"][len("هاتلي"):]
            changed += 1
    with open(SOURCES, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"changed {changed} openers")


if __name__ == "__main__":
    main()
