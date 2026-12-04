"""
The whole system in one place: Arabic question in, SQL + result rows out.

  question -> check_question   (refuse "delete / change ..." requests)      validator.py
           -> digits + schema linker ("ماشين ليرنينج" -> "تعلم الآلة")   normalize.py, schema_linker.py
           -> prompt (schema + value hints + 3 similar examples)        prompt_builder.py
           -> Qwen2.5-Coder-3B + our LoRA adapter (F3)                  llm.py
           -> extract_sql -> value repair                               llm.py, value_repair.py
           -> validate (one SELECT, known tables, LIMIT)                validator.py
           -> read-only executor                                        executor.py

eval/evaluate.py runs exactly this function on the dev questions, so the demo behaves
like the number we report.

Usage (on a GPU, e.g. Kaggle with the dataset nl2sql-arabic-adapter-f3 added as input):
  python src/pipeline.py "كام طالب في قسم علوم الحاسب؟"
  python src/pipeline.py --no-adapter "..."     (base model, to compare)
"""
import argparse
import os
import time
from pathlib import Path

import llm
from executor import run_query
from normalize import to_western_digits
from prompt_builder import build_prompt, load_similar_examples
from schema_linker import link
from validator import MAX_ROWS, check_question, validate
from value_repair import repair_values

# where the adapter is looked for, in order:
#   1. the NL2SQL_ADAPTER environment variable (any folder you like)
#   2. the private Kaggle dataset, when it is added as an input to a Kaggle notebook
#   3. a local copy in models/adapter_full_3b (too big for git, so not in the repo)
ROOT = Path(__file__).resolve().parent.parent
ADAPTER_PLACES = [
    os.environ.get("NL2SQL_ADAPTER"),
    # Kaggle mounts your own datasets under datasets/<user>/ (older notebooks: directly under input/)
    "/kaggle/input/datasets/yusufabozeid/nl2sql-arabic-adapter-f3/adapter_full_3b",
    "/kaggle/input/nl2sql-arabic-adapter-f3/adapter_full_3b",
    str(ROOT / "models" / "adapter_full_3b"),
]
K_EXAMPLES = 3  # best setting on dev (E2 k=3)


def find_adapter():
    for place in ADAPTER_PLACES:
        if place and Path(place, "adapter_config.json").exists():
            return place
    return None


def load(use_adapter=True):
    adapter = find_adapter() if use_adapter else None
    if use_adapter and adapter is None:
        # say it loudly: without the adapter the answers come from the base model
        print("WARNING: adapter not found, using the base model. Places checked:", ADAPTER_PLACES)
    llm.load_model(adapter=adapter)
    return adapter


def answer(question, max_rows=MAX_ROWS, use_linker=True, exclude_group=None):
    """Returns a dict with every step, so the UI can show it and the evaluation can score it:
    question, model_question, links, sql, ok, and columns + rows (if ok) or error (if not).
    refused=True means we did not even ask the model (a request to change the data).
    max_rows=None: no LIMIT added (evaluation). exclude_group: evaluation only, never show
    the model the question's own twin as an example."""
    out = {"question": question, "model_question": question, "links": [], "sql": None,
           "refused": False, "seconds": {}}

    reason = check_question(question)
    if reason:
        return {**out, "ok": False, "refused": True, "error": reason}

    start = time.time()
    q = to_western_digits(question)
    if use_linker:
        q, out["links"] = link(q)
    out["model_question"] = q

    examples = load_similar_examples(q, K_EXAMPLES, exclude_group=exclude_group)
    prompt = build_prompt(q, examples)
    out["seconds"]["prompt"] = time.time() - start

    start = time.time()
    raw = llm.generate(prompt)
    out["seconds"]["model"] = time.time() - start

    sql = repair_values(llm.extract_sql(raw))
    out["sql"] = sql
    checked = validate(sql, max_rows=max_rows)
    if not checked["ok"]:
        return {**out, "ok": False, "error": "rejected by the validator: " + checked["error"]}

    start = time.time()
    result = run_query(checked["sql"])
    out["seconds"]["database"] = time.time() - start
    out["sql"] = checked["sql"]
    # result is {"ok": True, "columns": [...], "rows": [...]} or {"ok": False, "error": "..."}
    return {**out, **result}


def message(out):
    """One short Arabic sentence for the user about what happened (the UI and the demo show it)."""
    error = out.get("error", "")
    if out["refused"]:
        if "empty" in error:
            return "اكتب سؤالك الأول."
        if "longer" in error:
            return "السؤال طويل جدًا. اكتبه في سطر أو اتنين."
        return "مش هقدر أنفّذ ده: النظام بيقرا الداتا بس، ومش بيمسح أو يعدّل أو يضيف."
    if not out["ok"]:
        if "seconds" in error:
            return "الاستعلام خد وقت طويل جدًا فوقفناه. جرّب سؤال أبسط."
        if "validator" in error and "only SELECT" not in error and "unknown table" not in error:
            return "الموديل كتب استعلام مش مسموح بيه، فما نفّذناهوش."
        # no such column / unknown table: usually the question asks about data we don't have
        return "مش قادر أجاوب السؤال ده من الداتا المتاحة. ممكن المعلومة دي مش متسجلة عندنا؟"
    if not out["rows"]:
        return "الاستعلام اشتغل، بس مفيش ولا نتيجة بتطابق السؤال."
    n = len(out["rows"])
    # Arabic counting: 1 and 2 have their own words, 3-10 take the plural, 11+ the singular
    if n == 1:
        return "لقيت نتيجة واحدة."
    if n == 2:
        return "لقيت نتيجتين."
    if n <= 10:
        return f"لقيت {n} نتايج."
    return f"لقيت {n} نتيجة."


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("question")
    parser.add_argument("--no-adapter", action="store_true", help="use the base model")
    args = parser.parse_args()

    adapter = load(use_adapter=not args.no_adapter)
    print("model:", llm.MODEL_NAME, "+", adapter or "no adapter")
    out = answer(args.question)
    if out["links"]:
        print("understood as:", out["model_question"])
    print("SQL:", out["sql"])
    if out["ok"]:
        print(out["columns"])
        for row in out["rows"][:20]:
            print(row)
    else:
        print("error:", out["error"])
    print(message(out))


if __name__ == "__main__":
    main()
