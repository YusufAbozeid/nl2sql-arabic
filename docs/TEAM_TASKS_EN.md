# Team Tasks: Phase 1 (end-to-end baseline)

## Where we are
- ✅ **Data is done:**
  - `data/university.db`
  - `data/questions.jsonl`: 192 questions
  - explained in `data/DATA_NOTES.md`
- ✅ **Executor is done:** `src/executor.py` (read-only + timeout + tests). It is waiting for review in **PR #1**.
- ⏳ **Remaining:** 4 parts, one owner each.

**Goal of this phase:** an Arabic question goes in, SQL comes out, it is executed, and we get our **first Execution Accuracy number** on the dev questions.
We don't need a good score yet. We need the whole pipeline working first, then we improve it.

---

## Before anything else (all four of us, first 2 days)
1. Clone the repo and set up the venv (commands at the end of this file).
2. Solve the exercises in `docs/sql_practice.md` **on your own**. Save your answers in `docs/practice/<your-name>.sql`.
3. Read `PLAN.md` and `data/DATA_NOTES.md`.
4. Read `src/executor.py` and make sure you can explain every line.

---

## Task split

| Part | Owner | Area |
|---|---|---|
| 🅰 SQL & Database | **Mostafa El-Sebaei** | Everything related to SQL and the database |
| 🅱 LLM & Prompting | **Yusuf** | NLP |
| 🅲 Arabic | **Ahmed Yasser** | NLP |
| 🅳 Evaluation & UI | **Khaled** | Evaluation, UI, and the report |

Yusuf and Ahmed can swap 🅱 and 🅲 if they want.

### 🅰 SQL & Database: Mostafa El-Sebaei
Mostafa also owns `executor.py` from now on, so he should review **PR #1** and understand it well.

**Files:** `src/validator.py` + `tests/test_validator.py`

**Function:** `validate(sql)` returns:
- if the SQL is OK: `{"ok": True, "sql": "..."}`
- if it is rejected: `{"ok": False, "error": "reason"}`

**To do:**
- [ ] Reject anything that is not a single `SELECT`, including `DELETE`, `DROP`, `UPDATE`, `INSERT`, and multiple statements separated by `;`.
- [ ] Reject tables that are not in the schema, and also `PRAGMA` and `ATTACH`.
- [ ] Add `LIMIT 100` if the query has no `LIMIT`.
- [ ] Tests: every question with category `unsafe` in `questions.jsonl` must be rejected.
- **Library:** `sqlglot`. Look up `sqlglot.parse`, `exp.Select`, and `find_all(exp.Table)`.
- **Later (next phase):** the self-correction loop. If a query fails, the error is sent back to the model to fix it.

### 🅱 LLM & Prompting: Yusuf
**Files:** `src/llm.py` + `src/prompt_builder.py`

**Functions:**
- `generate(prompt)` returns the model's text output.
- `build_prompt(question)` returns the full prompt.

**To do:**
- [ ] **Open model, no API** (team decision): Qwen-Coder Instruct, running on **Colab (T4 GPU)** with `transformers`. Start with the **1.5B** size so you can iterate quickly.
- [ ] Set up Colab: clone the repo with a GitHub token stored in Colab Secrets, then `pip install -r requirements.txt`.
- [ ] Use `do_sample=False`, so the same question always gives the same answer.
- [ ] First prompt (E0) is simple: the schema (from `data/schema.sql`) + the question + "return only SQL".
- [ ] Write a small function that extracts the SQL from the model's reply. The model sometimes adds text before it or wraps it in ```` ```sql ````.
- **Later:** few-shot examples (from dev only) and Arabic descriptions of the schema.
- **Phase 2 (with Ahmed):** LoRA fine-tuning on Ar-Spider + 1,500 Egyptian-dialect questions. Details in `PLAN.md` section 11.

### 🅲 Arabic: Ahmed Yasser
**Files:** `src/normalize.py` + `data/glossary.json` + `tests/test_normalize.py`

**Function:** `normalize(text)` returns the normalized text.

**To do:**
- [ ] Unify alef: أ إ آ → ا
- [ ] ى → ي at the end of a word, and ة → ه
- [ ] Remove diacritics (ً ٌ ٍ َ ُ ِ ّ ْ) and tatweel (ـ)
- [ ] Arabic-Indic digits to English: ٢٠٢٥ → 2025
- [ ] Tests for each rule.
- [ ] **Glossary:** a file that maps the words people use to the values in the database. Examples:
  - "سي إس" / "كمبيوتر ساينس" / "حاسبات" → department `علوم الحاسب`
  - "ماشين ليرنينج" → course `تعلم الآلة`
  - "الدكاترة" → table `instructors`
  - **Where to get the words:** the Egyptian versions of the questions in `questions.jsonl` (dev only).
- **Later:** a schema linker that finds glossary words in the question and adds them as hints to the prompt.

### 🅳 Evaluation & UI: Khaled
**Files:** `eval/metrics.py` + `eval/evaluate.py` + `tests/test_metrics.py`

**Functions:**
- `results_match(pred_rows, gold_rows)` returns `True` or `False`.
- `evaluate.py` is a script that loops over the dev questions and outputs a CSV and a score.

**To do:**
- [ ] `results_match`:
  - Row order does not matter, unless the gold SQL has `ORDER BY`.
  - Duplicates matter: `[1, 1]` ≠ `[1]`.
  - Round decimals: `2.5800001` = `2.58`.
- [ ] `evaluate.py` takes only questions with `split == "dev"` and `category == "answerable"`. For each question:
  - get the SQL from the model;
  - run both queries with `run_query`;
  - compare the two results;
  - write one row to the CSV.
- [ ] **Sanity check for the evaluation itself (the "cheating model"):** before trying any real model, make the "model" return the `gold_sql` itself. **The score must be 100%.** If it is lower, there is a bug in the metrics.
- [ ] Break down the score by difficulty (easy/medium/hard) and by dialect (msa/egyptian).
- **⛔ Do not** run anything on the `test` questions until the final evaluation.
- **Later:** the Streamlit UI.

---

## Phase 2 (after the pipeline works): our own model
- Take an open model (Qwen-Coder) and **fine-tune it with LoRA on Colab**.
- Training data: **Ar-Spider** (8,657 Arabic MSA questions, the Arabic version of the Spider paper from our brief) **+ 1,500 Egyptian-dialect questions that we create**.
- Evaluation: Ar-Spider's 1,034 questions (to compare with the paper's best result, **66.63% exact match**) + **200 Egyptian questions written fully by hand** + our own test questions.
- Goal: show with numbers that our Egyptian data makes the model understand the dialect without hurting MSA. No published paper covers Egyptian Arabic text-to-SQL.
- Everyone reviews **375** training questions and writes **50** evaluation questions by hand.
- Full details: `PLAN.md` section 11.

---

## How the parts fit together
```
Arabic question
   → normalize()        🅲 Ahmed
   → build_prompt()     🅱 Yusuf
   → generate()         🅱 Yusuf
   → validate()         🅰 Mostafa
   → run_query()        ✅ done
   → results_match()    🅳 Khaled (evaluation only)
```
**Important:** don't change any function **name** or the **format of what it returns** without telling the others. Each part depends on the one before it.
Once all four parts are merged into `main`, the first person to finish connects them in `src/pipeline.py`.

---

## Team rules
1. **Everyone writes their own code by hand.** The instructor will ask any of us about any line.
2. **One branch per part**, for example `feature/validator` or `feature/normalize`. Never push directly to `main`.
3. **Every Pull Request is reviewed by someone else.** The reviewer runs `pytest` before approving and must understand the code, not just click Approve.
4. **Before opening a PR,** all `pytest` tests must pass.
5. **Nobody** opens or tests on the `test` questions.
6. **No** API keys or tokens in the code.
7. **Once a week (1 hour):** each of us explains their code to the other three. This is our rehearsal for the discussion.

---

## Setup (once, on your machine)
```powershell
gh repo clone YusufAbozeid/nl2sql-arabic
cd nl2sql-arabic
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pytest
```
If `pytest` shows **passed**, you're all set.
⚠️ Use `py -3.12`, not `python`.
