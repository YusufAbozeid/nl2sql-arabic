"""
Schema linker (part 🅲): rewrite the names people use into the names stored in the database.

On our dev questions, 6 of the 31 errors of the fine-tuned model came from names like
"ماشين ليرنينج", "IS" or "داتا ستراكتشر": the model guessed a wrong course or department.
So before the prompt is built we replace those words with the real Arabic name:
    "مين اللي بيدرّس ماشين ليرنينج؟"  ->  "مين اللي بيدرّس تعلم الآلة؟"

Why rewrite the question, and not add a "glossary" line to the prompt?
The model was fine-tuned on one fixed prompt format. A new section in the prompt is text it
never saw in training. A rewritten question still looks like a normal question.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GLOSSARY_PATH = ROOT / "data" / "glossary.json"

# letters people write in more than one way: a term written with ا also matches أ إ آ, and so on
VARIANTS = {
    "ا": "[اأإآ]", "أ": "[اأإآ]", "إ": "[اأإآ]", "آ": "[اأإآ]",
    "ي": "[يى]", "ى": "[يى]",
    "ه": "[هة]", "ة": "[هة]",
}


def term_pattern(term):
    if term.isascii():
        words = [re.escape(w) for w in term.split()]
        body = r"\s+".join(words)
        # short all-caps abbreviations (IS, CS, ML) must match in capitals only,
        # otherwise "is" in an English phrase would become a department
        if len(term) <= 3 and term.isupper():
            return body
        return f"(?i:{body})"
    words = ["".join(VARIANTS.get(ch, re.escape(ch)) for ch in w) for w in term.split()]
    return r"\s+".join(words)


def load_glossary():
    data = json.loads(GLOSSARY_PATH.read_text(encoding="utf-8"))
    entries = []
    for section in ("departments", "courses"):
        for real_name, terms in data[section].items():
            for term in terms:
                entries.append((term, real_name))
    # longest first, so "داتابيز" inside "ادفانسد داتابيز" is not replaced on its own
    entries.sort(key=lambda e: len(e[0]), reverse=True)
    return entries


def build_regex(entries):
    alternatives = "|".join(f"(?P<t{i}>{term_pattern(term)})" for i, (term, _) in enumerate(entries))
    # (?<!\w) and (?!\w): whole words only.
    # pre: a glued و / ب / ف ("بالديب ليرنينج") is kept.
    # (?:الـ?\s*)?: "الـ NLP" and "الديب ليرنينج" lose their "ال", the real name brings its own.
    return re.compile(r"(?<!\w)(?P<pre>[وبف]?)(?:الـ?\s*)?(?:" + alternatives + r")(?!\w)")


ENTRIES = None
REGEX = None


def link(question):
    """Returns the question with known terms replaced, and the list of (found, replaced_by)."""
    global ENTRIES, REGEX
    if REGEX is None:
        ENTRIES = load_glossary()
        REGEX = build_regex(ENTRIES)

    found = []

    def replace(match):
        for name, value in match.groupdict().items():
            if name.startswith("t") and value is not None:
                real_name = ENTRIES[int(name[1:])][1]
                found.append((match.group(0).strip(), real_name))
                return match.group("pre") + real_name
        return match.group(0)

    return REGEX.sub(replace, question), found
