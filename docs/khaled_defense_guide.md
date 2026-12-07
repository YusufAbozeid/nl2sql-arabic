# Khaled's Code Mastery & Defense Study Guide

Use this guide before the weekly code walkthrough and instructor defense (Team Rules #1 and #7).

---

## 1. Files You Own & What Every Function Does

### `eval/metrics.py`
- **`clean_row(row)`:** Rounds floats inside a result tuple to 2 decimal places (`round(v, 2)`) so SQLite float noise (e.g., `2.5800001` vs `2.58` from `AVG`) matches cleanly.
- **`results_match(pred_rows, gold_rows, ordered=False)`:**
  - Compares query *outputs*, not SQL strings (`COUNT(*)` and `COUNT(student_id)` both pass).
  - If `ordered=True`, compares lists directly (`pred == gold`).
  - Otherwise sorts both lists (`sorted(pred, key=repr) == sorted(gold, key=repr)`) — using `sorted()` instead of `set()` preserves duplicates (`[1, 1] != [1]`), and `key=repr` avoids `TypeError` when sorting rows that mix `None`, numbers, and strings.
- **`has_order_by(sql)`:** Parses `sql` with `sqlglot.parse_one(..., read="sqlite")` and checks `tree.args.get("order") is not None`. Only an **outer** `ORDER BY` makes row order meaningful (an `ORDER BY` inside a subquery like `IN (SELECT ... ORDER BY ... LIMIT 1)` does not).
- **`is_syntax_valid(sql)`:** Parses `sql` with `sqlglot.parse(..., read="sqlite")` and confirms there is exactly 1 non-`Command` statement — separating syntax validity from semantic/execution correctness.

### `eval/evaluate.py`
- **`score_question(q, use_linker)`:**
  - Calls `pipeline.answer(q["question"], max_rows=None, use_linker=use_linker, exclude_group=q["group_id"])`.
  - **Why `max_rows=None`?** In the UI we cap at `LIMIT 100`, but in evaluation we must compare the *full* result against `gold_sql` (e.g., all 500 students).
  - **Why `exclude_group=q["group_id"]`?** Each meaning appears twice in `questions.jsonl` (MSA + Egyptian with the same `group_id`). Excluding the group prevents `load_similar_examples()` from showing the model the question's own twin as a few-shot example (data leakage).
  - Records `syntax_valid`, `exec_valid`, `prompt_s`, `model_s`, `db_s`, `total_s`, and `correct`.
- **`--cheat` flag:** Monkeypatches `llm.generate` to return `q["gold_sql"]` so the entire pipeline (`normalize` → `prompt` → `extract` → `repair` → `validate` → `run_query` → `results_match`) is sanity-checked with no GPU. Must print **100.0%** (`97/97`).
- **`--split test --final` guard:** Refuses to read `test` rows unless `--final` is explicitly passed.

### `eval/error_analysis.py`
- Joins saved predictions (`results/f3/dev_full_3b.jsonl` and `dev_base_3b.jsonl`) with `data/questions.jsonl` (`split == "dev"` only).
- Separates **Syntax Valid** (`97/97 = 100%`), **Executed Without Error** (`93/97 = 95.9%`), and **Execution Accuracy** (`66/97 = 68.0%` without linker).
- Categorizes all 31 pre-linker failures by root cause (`dialect_or_semantic_misunderstanding`, `unlinked_entity_or_transliteration`, `missing_left_join_or_null_filter`, `schema_column_or_exec_error`, `extra_output_column`, `wrong_query_logic_or_aggregation`, `wrong_self_join_logic`) and summarizes accuracy by `skills` tags.

### `tests/test_metrics.py` & `tests/test_evaluate.py`
- Verify order-insensitivity vs. `ordered=True`, duplicate sensitivity, float rounding, mixed-type sorting (`None` + `int` + `str`), outer-only `ORDER BY`, `is_syntax_valid`, latency recording, and syntax vs. execution separation.

### `app.py` (Streamlit UI)
- **`@st.cache_resource def load_model()`:** Loads the 3B model + LoRA adapter **once** per server process; without this, Streamlit reruns would reload 6.8 GB onto the GPU and crash with OOM.
- **RTL/LTR CSS:** Sets `direction: rtl; text-align: right` for Arabic text/inputs/sidebar, and `direction: ltr; text-align: left` for `code`, `pre`, `[data-testid="stCode"]`, and `[data-testid="stDataFrame"]`.
- **Single source of truth:** Calls `pipeline.answer()` directly — the exact same function scored by `eval/evaluate.py`.

### `src/executor.py` (Required Reading for Everyone)
- **`get_connection()`:** Opens `university.db` via SQLite URI `file:...?mode=ro` (Layer 2: OS/SQLite read-only file mode) and registers `conn.set_authorizer(only_reads)` (Layer 3: blocks `ATTACH`, `PRAGMA`, and any write action outside `ALLOWED_ACTIONS`).
- **`run_query(sql, timeout=5)`:** Registers `conn.set_progress_handler(too_slow, 1000)` (checks elapsed time every 1,000 VM steps and aborts if `> 5s`, returning `"query took more than 5 seconds"`). Always closes `conn` in `finally`.

---

## 2. Quick Answers to the 12 Expected Defense Questions (`PLAN.md` §10)

1. **Why SQLite & how do you guarantee no writes?** Single-file, zero-server, supports `mode=ro` natively (matching brief). Writes are blocked by 3 independent layers: (1) `check_question` + `sqlglot` AST `validate()`, (2) `file:...?mode=ro`, (3) `set_authorizer(only_reads)`.
2. **Exact Match vs. Execution Accuracy?** EM compares SQL clause structure (penalizes valid alternative SQL like `JOIN` vs subquery); EX compares executed rows (fairer to valid SQL variants, though coincidental row matches are possible). Measuring both follows Spider/Ar-Spider standards.
3. **Where do few-shot examples come from & how did you prevent leakage?** Only from `split == "dev"` and `category == "answerable"`, ranked by Jaccard similarity, with `exclude_group=q["group_id"]` so a question's MSA/Egyptian twin is never shown. `test` was split by `group_id` and run once with `--final`.
4. **Most common model errors & how did you reduce them?** Before the schema linker, dialect/semantic misunderstandings (9/31) and unlinked transliterations/abbreviations like `"ماشين ليرنينج"` / `"IS"` (6/31). Adding `schema_linker.py` (+6.3 pts on Egyptian dev) and `value_repair.py` (+7.2 pts in E0+R) directly targeted these.
5. **How much did Egyptian dialect hurt/help?** On the base 3B model, Egyptian was 24 points behind MSA (`54%` vs `78%` dev). Fine-tuning with 1,500 Egyptian questions + schema linking brought Egyptian to `66.7%` dev and `72.7%` test, and controlled ablation proved `+10` points (`58% -> 68%`) on Egyptian with `0` loss on MSA (`54% = 54%`).
6. **What happens line-by-line if someone types `"امسح كل الطلاب"`?** `pipeline.answer()` calls `check_question()` (`src/validator.py`). `normalize()` strips diacritics/hamza → `words[0]` is `"امسح"`, which is in `WRITE_VERBS` → returns `"the question asks to change the data..."` → `answer()` returns immediately with `refused=True, ok=False, sql=None` without ever calling the LLM or database.
7. **Would this scale to 100 tables?** Sending the full `CREATE TABLE` prompt would hit context limits; to scale, we would extend `schema_linker.py` with embedding/retrieval-based table pruning so only relevant tables enter `prompt_builder.py`.
8. **How is latency measured & where does time go?** `time.time()` wraps prompt building (`prompt`), LLM generation (`model`), and SQLite execution (`database`) in `pipeline.answer()`. Almost all time (`3–7 s` on RTX 3070) is in `llm.generate()`; DB execution is milliseconds.
9. **Why LoRA instead of full fine-tuning, and what are `r` & `alpha`?** Full fine-tuning of 3B weights won't fit in a free 15 GB T4 GPU. LoRA freezes base weights and trains ~1% (~30M) low-rank adapter weights of rank `r=16` scaled by `lora_alpha=32` (`2 * r`).
10. **How did you ensure Egyptian eval questions stayed out of training?** `data/eval/egyptian_eval_50.jsonl` was rewritten from `Ar_dev_spider.json` (the 20 held-out Spider databases), while `data/egyptian/sources.jsonl` (1,500 questions) came strictly from the Ar-Spider `train` databases.
11. **Why is our Ar-Spider EM (59.0%) lower than Ar-Spider paper (66.63%) while EX is 61.2%?** We used a general 3B generative model with 1 epoch of LoRA and schema-only prompts (no graph encoder, no schema linking on Ar-Spider, no test-time DB value lookup). Still, LoRA doubled EM from `28.5%` to `59.0%`.
12. **How was the Egyptian data created & what was AI's role?** Drafted with an AI assistant (Claude) from Ar-Spider train / dev questions without changing gold SQL, and every gold SQL was checked by execution. This is disclosed in `README.md`, `data/eval/README.md`, and `report/report.md`.
