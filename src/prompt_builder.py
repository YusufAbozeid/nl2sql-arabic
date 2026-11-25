import json
import re
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCHEMA_PATH = ROOT / "data" / "schema.sql"
DB_PATH = ROOT / "data" / "university.db"
QUESTIONS_PATH = ROOT / "data" / "questions.jsonl"


def load_schema():
    return SCHEMA_PATH.read_text(encoding="utf-8")


def load_value_hints():
    # the model can't see the data, so it guesses names (e.g. drops "ال").
    # giving it the real names fixes part of that.
    uri = "file:" + DB_PATH.as_posix() + "?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    depts = [row[0] for row in conn.execute("SELECT name_ar FROM departments")]
    courses = [row[0] for row in conn.execute("SELECT title_ar FROM courses")]
    conn.close()
    return (
        "Department names (use exactly): " + ", ".join(depts) + "\n"
        "Course titles (use exactly): " + ", ".join(courses)
    )


def load_examples(n, exclude_group=None):
    # few-shot examples come from the DEV split only, never from test.
    # exclude_group: don't show the model the same question we are asking it.
    examples = []
    seen_groups = set()
    with open(QUESTIONS_PATH, encoding="utf-8") as f:
        for line in f:
            q = json.loads(line)
            if q["split"] != "dev" or q["category"] != "answerable":
                continue
            if q["group_id"] == exclude_group or q["group_id"] in seen_groups:
                continue
            seen_groups.add(q["group_id"])
            examples.append((q["question"], q["gold_sql"]))
            if len(examples) == n:
                break
    return examples


def word_set(text):
    # normalized words (same normalize as value_repair, so "الطلاب" and "طلاب" match)
    from value_repair import normalize
    text = re.sub(r"[^\w\s]", " ", text)
    return set(normalize(text).split())


def similarity(a, b):
    # Jaccard: shared words / all words. 1.0 = same words, 0.0 = nothing in common
    wa, wb = word_set(a), word_set(b)
    if not wa or not wb:
        return 0.0
    return len(wa & wb) / len(wa | wb)


def load_similar_examples(question, n, exclude_group=None):
    # the first-N examples hurt us on Colab (unrelated questions made the model drop "ال").
    # so we pick the N dev questions that share the most words with this question.
    candidates = []
    with open(QUESTIONS_PATH, encoding="utf-8") as f:
        for line in f:
            q = json.loads(line)
            if q["split"] != "dev" or q["category"] != "answerable":
                continue
            if q["group_id"] == exclude_group:
                continue
            candidates.append((similarity(question, q["question"]), q))

    candidates.sort(key=lambda pair: pair[0], reverse=True)
    examples, seen_groups = [], set()
    for score, q in candidates:
        if q["group_id"] in seen_groups:  # don't show the MSA and Egyptian twin of the same example
            continue
        seen_groups.add(q["group_id"])
        examples.append((q["question"], q["gold_sql"]))
        if len(examples) == n:
            break
    return examples


def build_prompt(question, examples=None, schema=None, hints=None):
    if schema is None:
        schema = load_schema()
    if hints is None:
        hints = load_value_hints()

    prompt = "Database schema:\n" + schema + "\n\n" + hints + "\n\n"
    for ex_question, ex_sql in examples or []:
        prompt += "Question: " + ex_question + "\nSQL: " + ex_sql + "\n\n"
    prompt += "Question: " + question + "\nSQL:"
    return prompt
