"""
The whole system in one place: Arabic question in, SQL + result rows out.

  question -> prompt (schema + value hints + 3 similar examples)
           -> Qwen2.5-Coder-3B + our LoRA adapter (F3)
           -> extract_sql -> value repair -> read-only executor

These are the same steps eval_dev.py measured (68.0% on our dev questions), so the
demo behaves like the number we report.

Usage (on a GPU, e.g. Kaggle with the dataset nl2sql-arabic-adapter-f3 added as input):
  python src/pipeline.py "كام طالب في قسم علوم الحاسب؟"
  python src/pipeline.py --no-adapter "..."     (base model, to compare)
"""
import argparse
import os
from pathlib import Path

import llm
from executor import run_query
from prompt_builder import build_prompt, load_similar_examples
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


def answer(question):
    examples = load_similar_examples(question, K_EXAMPLES)
    prompt = build_prompt(question, examples)
    sql = repair_values(llm.extract_sql(llm.generate(prompt)))
    result = run_query(sql)
    # result is {"ok": True, "columns": [...], "rows": [...]} or {"ok": False, "error": "..."}
    return {"question": question, "sql": sql, **result}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("question")
    parser.add_argument("--no-adapter", action="store_true", help="use the base model")
    args = parser.parse_args()

    adapter = load(use_adapter=not args.no_adapter)
    print("model:", llm.MODEL_NAME, "+", adapter or "no adapter")
    out = answer(args.question)
    print("SQL:", out["sql"])
    if out["ok"]:
        print(out["columns"])
        for row in out["rows"][:20]:
            print(row)
    else:
        print("error:", out["error"])


if __name__ == "__main__":
    main()
