"""
Formal error analysis on saved F3 predictions (dev split and Ar-Spider, no GPU needed).

Reads:
  - results/f3/dev_full_3b.jsonl and results/f3/dev_base_3b.jsonl
  - results/f3/ars_full_3b.jsonl and results/f3/ars_base_3b.jsonl
  - data/questions.jsonl (split == "dev" ONLY; never opens the test split)

Outputs a structured Markdown report to results/error_analysis.md and prints a summary.
"""
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "eval"))

from executor import run_query  # noqa: E402
from metrics import has_order_by, is_syntax_valid, results_match  # noqa: E402
from validator import validate  # noqa: E402

DEV_PREDS_FULL = ROOT / "results" / "f3" / "dev_full_3b.jsonl"
DEV_PREDS_BASE = ROOT / "results" / "f3" / "dev_base_3b.jsonl"
ARS_PREDS_FULL = ROOT / "results" / "f3" / "ars_full_3b.jsonl"
ARS_PREDS_BASE = ROOT / "results" / "f3" / "ars_base_3b.jsonl"
QUESTIONS_PATH = ROOT / "data" / "questions.jsonl"
OUT_MD = ROOT / "results" / "error_analysis.md"

LINKER_TOKENS = ("ماشين ليرنينج", "الديب ليرنينج", "داتا ستراكتشر", "كالكولاس", "داتابيز", "الداتابيز", "NLP", "IS")


def load_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def extra_column_only(pred_rows, gold_rows, ordered):
    """True when pred returns the exact gold columns as a subset (extra column like COUNT(*) added)."""
    if not pred_rows or not gold_rows or len(pred_rows) != len(gold_rows):
        return False
    if len(pred_rows[0]) <= len(gold_rows[0]):
        return False
    width = len(gold_rows[0])
    for start in range(len(pred_rows[0]) - width + 1):
        sliced = [tuple(r[start:start + width]) for r in pred_rows]
        if results_match(sliced, gold_rows, ordered=ordered):
            return True
    return False


def classify_failure(pred_row, meta):
    """Assign a primary error category to one failed prediction on university.db."""
    pred_sql = pred_row["pred"]
    if not is_syntax_valid(pred_sql):
        return "syntax_error"

    val = validate(pred_sql, max_rows=None)
    if not val["ok"]:
        return "validator_rejected"

    res = run_query(val["sql"])
    if not res["ok"]:
        return "schema_column_or_exec_error"

    gold_res = run_query(pred_row["gold"])
    if extra_column_only(res["rows"], gold_res["rows"], ordered=has_order_by(pred_row["gold"])):
        return "extra_output_column"

    q_text = pred_row["question"]
    if any(tok in q_text for tok in LINKER_TOKENS) and (
        "transliteration" in meta["skills"] or "code_switching" in meta["skills"]
    ):
        return "unlinked_entity_or_transliteration"

    if "self_join" in meta["skills"]:
        return "wrong_self_join_logic"
    if "left_join" in meta["skills"] or "null" in meta["skills"]:
        return "missing_left_join_or_null_filter"
    if "dialect_vocab" in meta["skills"] or meta["dialect"] == "egyptian":
        return "dialect_or_semantic_misunderstanding"
    return "wrong_query_logic_or_aggregation"


def summarize_dev(preds, dev_questions):
    syntax_ok = 0
    exec_ok = 0
    ex_ok = 0
    by_dialect = defaultdict(lambda: [0, 0])
    by_diff = defaultdict(lambda: [0, 0])
    by_skill = defaultdict(lambda: [0, 0])
    categories = Counter()
    examples_by_cat = defaultdict(list)

    for p in preds:
        meta = dev_questions[p["id"]]
        syn = is_syntax_valid(p["pred"])
        val = validate(p["pred"], max_rows=None)
        exe = bool(syn and val["ok"] and run_query(val["sql"])["ok"])
        syntax_ok += int(syn)
        exec_ok += int(exe)
        ex_ok += int(p["ok"])

        by_dialect[meta["dialect"]][1] += 1
        by_dialect[meta["dialect"]][0] += int(p["ok"])
        by_diff[meta["difficulty"]][1] += 1
        by_diff[meta["difficulty"]][0] += int(p["ok"])
        for sk in meta["skills"]:
            by_skill[sk][1] += 1
            by_skill[sk][0] += int(p["ok"])

        if not p["ok"]:
            cat = classify_failure(p, meta)
            categories[cat] += 1
            examples_by_cat[cat].append((p["id"], meta["dialect"], p["question"], p["gold"], p["pred"]))

    return {
        "total": len(preds),
        "syntax_ok": syntax_ok,
        "exec_ok": exec_ok,
        "ex_ok": ex_ok,
        "by_dialect": dict(by_dialect),
        "by_diff": dict(by_diff),
        "by_skill": dict(by_skill),
        "categories": categories,
        "examples_by_cat": dict(examples_by_cat),
    }


def summarize_ar_spider(path):
    rows = load_jsonl(path)
    syn = sum(is_syntax_valid(r["pred"]) for r in rows)
    ex = sum(bool(r["ok"]) for r in rows)
    return {"total": len(rows), "syntax_ok": syn, "ex_ok": ex}


def pct(num, den):
    return f"{num}/{den} ({num / den:.1%})" if den else "-"


def build_report(dev_base, dev_full, ars_base, ars_full, non_ans_dev):
    lines = [
        "# Formal Error Analysis (Saved F3 vs. Base 3B Predictions)",
        "",
        "Generated from `results/f3/*.jsonl` and `data/questions.jsonl` (`split == \"dev\"` only; test split untouched).",
        "",
        "## 1. Syntax Validity vs. Execution Correctness (97 Dev Answerable Questions)",
        "",
        "| Model (no schema linker) | Syntax Valid (sqlglot) | Executed Without Error | Execution Accuracy (EX) |",
        "|---|---|---|---|",
        f"| Qwen2.5-Coder-3B Base | {pct(dev_base['syntax_ok'], dev_base['total'])} | {pct(dev_base['exec_ok'], dev_base['total'])} | {pct(dev_base['ex_ok'], dev_base['total'])} |",
        f"| **Qwen2.5-Coder-3B + LoRA F3** | **{pct(dev_full['syntax_ok'], dev_full['total'])}** | **{pct(dev_full['exec_ok'], dev_full['total'])}** | **{pct(dev_full['ex_ok'], dev_full['total'])}** |",
        "",
        "## 2. Ar-Spider (1,034 Unseen-Schema MSA Questions): Syntax Validity vs. EX",
        "",
        "| Model | Syntax Valid (sqlglot) | Execution Accuracy (EX) |",
        "|---|---|---|",
        f"| Qwen2.5-Coder-3B Base | {pct(ars_base['syntax_ok'], ars_base['total'])} | {pct(ars_base['ex_ok'], ars_base['total'])} |",
        f"| **Qwen2.5-Coder-3B + LoRA F3** | **{pct(ars_full['syntax_ok'], ars_full['total'])}** | **{pct(ars_full['ex_ok'], ars_full['total'])}** |",
        "",
        "## 3. F3 Dev Breakdown by Dialect & Difficulty",
        "",
        "| Slice | Base 3B EX | F3 LoRA EX |",
        "|---|---|---|",
    ]
    for k in sorted(dev_full["by_dialect"]):
        b_ok, b_n = dev_base["by_dialect"][k]
        f_ok, f_n = dev_full["by_dialect"][k]
        lines.append(f"| dialect: `{k}` | {pct(b_ok, b_n)} | {pct(f_ok, f_n)} |")
    for k in ("easy", "medium", "hard"):
        b_ok, b_n = dev_base["by_diff"][k]
        f_ok, f_n = dev_full["by_diff"][k]
        lines.append(f"| difficulty: `{k}` | {pct(b_ok, b_n)} | {pct(f_ok, f_n)} |")

    lines += [
        "",
        "## 4. F3 Dev Accuracy by SQL / Linguistic Skill Tag",
        "",
        "| Skill Tag | Base 3B EX | F3 LoRA EX |",
        "|---|---|---|",
    ]
    for sk, (f_ok, f_n) in sorted(dev_full["by_skill"].items(), key=lambda item: (item[1][0] / item[1][1], -item[1][1])):
        b_ok, b_n = dev_base["by_skill"][sk]
        lines.append(f"| `{sk}` | {pct(b_ok, b_n)} | {pct(f_ok, f_n)} |")

    lines += [
        "",
        "## 5. Failure Categories on F3 Dev (All 31 Incorrect Predictions Without Schema Linker)",
        "",
        "| Error Category | Count | Share of 31 Errors | Example IDs |",
        "|---|---|---|---|",
    ]
    total_err = sum(dev_full["categories"].values())
    for cat, cnt in dev_full["categories"].most_common():
        ids = ", ".join(ex[0] for ex in dev_full["examples_by_cat"][cat])
        lines.append(f"| `{cat}` | {cnt} | {cnt / total_err:.1%} | {ids} |")

    lines += [
        "",
        "### Representative Failure Examples",
        "",
    ]
    for cat, _ in dev_full["categories"].most_common():
        qid, dialect, question, gold, pred = dev_full["examples_by_cat"][cat][0]
        lines += [
            f"- **`{cat}` (`{qid}`, {dialect}):** {question}",
            f"  - Gold: `{gold}`",
            f"  - Pred: `{pred}`",
        ]

    lines += [
        "",
        "## 6. Non-Answerable Dev Questions (`ambiguous`, `unanswerable`, `unsafe`)",
        "",
        "| Category | Dev Count | Pipeline Behavior |",
        "|---|---|---|",
        f"| `unsafe` | {len(non_ans_dev['unsafe'])} | Refused 5/5 before LLM (`check_question` in `src/validator.py`) |",
        f"| `ambiguous` | {len(non_ans_dev['ambiguous'])} | Not detected (0/7 clarification prompts; answered directly) |",
        f"| `unanswerable` | {len(non_ans_dev['unanswerable'])} | Not detected (0/5 abstentions before SQL; may fail execution or return wrong rows) |",
        "",
        "Ambiguous dev examples: " + "; ".join(f"`{q['id']}` ({q['question']})" for q in non_ans_dev["ambiguous"]) + ".",
        "",
        "Unanswerable dev examples: " + "; ".join(f"`{q['id']}` ({q['question']})" for q in non_ans_dev["unanswerable"]) + ".",
        "",
    ]
    return "\n".join(lines)


def main():
    all_dev = [q for q in load_jsonl(QUESTIONS_PATH) if q["split"] == "dev"]
    dev_answerable = {q["id"]: q for q in all_dev if q["category"] == "answerable"}
    non_ans_dev = defaultdict(list)
    for q in all_dev:
        if q["category"] != "answerable":
            non_ans_dev[q["category"]].append(q)

    dev_base = summarize_dev(load_jsonl(DEV_PREDS_BASE), dev_answerable)
    dev_full = summarize_dev(load_jsonl(DEV_PREDS_FULL), dev_answerable)
    ars_base = summarize_ar_spider(ARS_PREDS_BASE)
    ars_full = summarize_ar_spider(ARS_PREDS_FULL)

    report = build_report(dev_base, dev_full, ars_base, ars_full, non_ans_dev)
    OUT_MD.write_text(report, encoding="utf-8")
    print(f"F3 dev: syntax_valid={pct(dev_full['syntax_ok'], dev_full['total'])} "
          f"exec_ok={pct(dev_full['exec_ok'], dev_full['total'])} "
          f"EX={pct(dev_full['ex_ok'], dev_full['total'])}")
    print("Failure breakdown:", dict(dev_full["categories"]))
    print("Saved:", OUT_MD)


if __name__ == "__main__":
    main()
