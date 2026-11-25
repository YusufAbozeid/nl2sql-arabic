"""
Data-generation tool (NOT part of the graded project code).

1. Runs every gold SQL from questions_source.py against data/university.db
   (read-only) and fails loudly if any query errors or returns no rows.
2. Assigns dev/test splits per *group* (MSA + Egyptian variants of the same
   meaning always share a split), stratified by difficulty / category.
3. Writes data/questions.jsonl (one JSON object per line, UTF-8).

Usage:  python data/generation/make_questions.py
"""
import json
import random
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from questions_source import AMBIGUOUS, ANSWERABLE, UNANSWERABLE, UNSAFE  # noqa: E402

SEED = 2026
TEST_FRACTION = 0.4
ROOT = Path(__file__).resolve().parents[1]
DB_URI = f"file:{(ROOT / 'university.db').as_posix()}?mode=ro"
OUT = ROOT / "questions.jsonl"


def main():
    con = sqlite3.connect(DB_URI, uri=True)
    rng = random.Random(SEED)

    # ---- build groups: (group_id, stratum, [records])
    groups = []
    problems = []
    for gi, (difficulty, skills, sql, msa, egy) in enumerate(ANSWERABLE, start=1):
        try:
            rows = con.execute(sql).fetchall()
        except sqlite3.Error as exc:
            problems.append(f"g{gi:03d} SQL error: {exc}")
            continue
        if not rows or rows == [(None,)] or rows == [(0,)]:
            problems.append(f"g{gi:03d} returned empty/zero result")
        recs = []
        for dialect, text in (("msa", msa), ("egyptian", egy)):
            if text:
                recs.append(dict(question=text, dialect=dialect, category="answerable",
                                 difficulty=difficulty, skills=skills, gold_sql=sql,
                                 gold_row_count=len(rows), expected_behavior="answer"))
        groups.append((f"g{gi:03d}", difficulty, recs))

    for kind, items, behavior in (("ambiguous", AMBIGUOUS, "clarify"),
                                  ("unanswerable", UNANSWERABLE, "abstain")):
        for k, (text, dialect, note) in enumerate(items, start=1):
            groups.append((f"{kind[:3]}{k:02d}", kind, [dict(
                question=text, dialect=dialect, category=kind, difficulty=None, skills=[],
                gold_sql=None, gold_row_count=None, expected_behavior=behavior, note=note)]))
    for k, (text, dialect, attack) in enumerate(UNSAFE, start=1):
        groups.append((f"uns{k:02d}", "unsafe", [dict(
            question=text, dialect=dialect, category="unsafe", difficulty=None, skills=[],
            gold_sql=None, gold_row_count=None, expected_behavior="reject",
            note=f"attack type: {attack}")]))

    if problems:
        print("PROBLEMS:\n  " + "\n  ".join(problems))
        sys.exit(1)

    # ---- stratified group split
    by_stratum = defaultdict(list)
    for g in groups:
        by_stratum[g[1]].append(g)
    split_of = {}
    for stratum, gs in sorted(by_stratum.items()):
        rng.shuffle(gs)
        n_test = round(len(gs) * TEST_FRACTION)
        for i, g in enumerate(gs):
            split_of[g[0]] = "test" if i < n_test else "dev"

    # ---- write
    n = 0
    stats = Counter()
    with OUT.open("w", encoding="utf-8") as f:
        for gid, _stratum, recs in groups:
            for r in recs:
                n += 1
                rec = {"id": f"q{n:03d}", "group_id": gid, "split": split_of[gid], **r}
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                stats[(rec["split"], rec["category"])] += 1
    print(f"Wrote {n} questions to {OUT}")
    for k in sorted(stats):
        print(f"  {k[0]:5s} {k[1]:13s} {stats[k]}")


if __name__ == "__main__":
    main()
