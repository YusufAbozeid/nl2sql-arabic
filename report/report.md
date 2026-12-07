# Technical Report: Arabic Natural Language to SQL (MSA + Egyptian Arabic)

**Course Project:** Project 3 — Natural Language to SQL (`Machine learning Projects.pdf`)  
**Team & Responsibilities:**
- **Mostafa El-Sebaei:** SQL & Database (`src/validator.py`, `src/executor.py`, safety tests)
- **Yusuf Abozeid:** LLM, Prompting, Fine-tuning & Pipeline (`src/llm.py`, `src/prompt_builder.py`, `src/pipeline.py`, `train/`)
- **Ahmed Yasser:** Arabic Normalization, Glossary & Schema Linking (`src/normalize.py`, `data/glossary.json`, `src/schema_linker.py`)
- **Khaled:** Evaluation, Error Analysis, UI & Technical Report (`eval/metrics.py`, `eval/evaluate.py`, `eval/error_analysis.py`, `app.py`, `report/report.md`)

---

## 1. Executive Summary & Project Scope

This project implements an end-to-end **Arabic Natural Language to SQL** system that translates user questions written in **Modern Standard Arabic (MSA)** or **Egyptian Arabic** into safe, read-only SQLite queries over a university database, executes them, and presents both the SQL and the resulting rows in an Arabic RTL web interface.

Relative to the Project 3 brief (`Machine learning Projects.pdf`):
- **Core requirements met:** Relational SQLite schema (`data/schema.sql`), paired question–SQL dataset with strict dev/test separation (`data/questions.jsonl`), schema grounding, SQL validation + multi-layer read-only execution, Exact Match (EM) and Execution Accuracy (EX) evaluation, syntax validity vs. execution correctness tracking, error analysis, and a Streamlit demo (`app.py`).
- **Original extension:** Published Arabic text-to-SQL work (Ar-Spider) covers MSA only. We created **1,500 Egyptian Arabic rewrites** of Ar-Spider training questions plus **50 paired MSA/Egyptian evaluation questions**, fine-tuned **Qwen2.5-Coder-3B-Instruct** with **LoRA**, and verified via ablation that Egyptian training data adds **+10.0 percentage points** on Egyptian questions (`58.0%` → `68.0%` EX) with **0 loss on MSA** (`54.0%` = `54.0%`).

---

## 2. Research Connection

### 2.1 Yu et al. (2018) — *Spider: A Large-Scale Human-Labeled Dataset for Complex and Cross-Domain Semantic Parsing and Text-to-SQL Task* (EMNLP)
- **Problem:** Prior text-to-SQL datasets tested on a single schema or leaked database schemas between train and test, preventing evaluation of cross-domain generalization and complex SQL (`JOIN`, `GROUP BY`, `HAVING`, `ORDER BY`, nested queries, set operations).
- **Method:** Introduced 10,181 questions and 5,693 unique complex SQL queries across 200 databases (138 domains), split so train, dev, and test databases are completely disjoint, categorized into four difficulty levels (`easy`, `medium`, `hard`, `extra hard`).
- **Evaluation:** Introduced **Exact Set Match (EM)** (comparing SQL clauses structurally without string-value matching) alongside **Execution Accuracy (EX)**.
- **Limitations:** English-only questions and English database values; EM penalizes semantically equivalent SQL written with a different structure (e.g., `JOIN` vs. subquery).
- **How it informed our work:** We used Spider's train/dev database-disjoint evaluation principle, reported both EX and official Spider EM (`train/eval_em.py`), stratified our custom university questions across difficulty tiers, and adopted Spider's unseen-schema evaluation setup via Ar-Spider.

### 2.2 Almohaimeed et al. (2024) — *Ar-Spider: Arabic Text-to-SQL* (ACM SAC 2024)
- **Problem:** Lack of large-scale complex cross-domain Arabic text-to-SQL benchmarks.
- **Method:** Translated Spider into **Modern Standard Arabic** (8,657–8,659 training questions and 1,034 dev evaluation questions across 20 unseen databases) and evaluated graph-based semantic parsers (`S2SQL + XLM-R`, `LGESQL + XLM-R`), achieving a best result of **66.63% Exact Match** (`LGESQL + XLM-R + CSR`).
- **Evaluation & Limitations:** Evaluated on MSA only using EM; did not evaluate generative LLMs or Arabic dialects (such as Egyptian Arabic); Spider database cell values remain in English even though questions are in Arabic.
- **How it informed our work:** Ar-Spider serves both as our cross-domain benchmark (evaluating all 1,034 questions with the official Spider evaluator) and as the MSA backbone for our LoRA fine-tuning, onto which we added 1,500 Egyptian Arabic rewrites and in-domain Arabic-valued university questions.

---

## 3. Database & Evaluation Datasets

### 3.1 University Database (`data/university.db`, `data/schema.sql`)
- **Structure (7 normalized tables):** `departments` (8), `instructors` (38), `students` (500), `courses` (54), `course_prerequisites` (22, many-to-many self-reference on `courses`), `semesters` (9, Fall 2023–Summer 2026), and `enrollments` (4,243, with `UNIQUE(student_id, course_id, semester_id)` and indexes on FK columns).
- **Design Rationale:** English table/column identifiers (matching real-world enterprise schemas and stronger LLM SQL priors) paired with **Arabic text values** (e.g., `city = 'القاهرة'`, `title_ar = 'تعلم الآلة'`). This creates a realistic cross-lingual schema/value-linking challenge.
- **Reproducibility:** Generated deterministically by `data/generation/build_db.py` with `SEED = 2026` (`random.Random(2026)`). Synthetic names/grades avoid any personal data exposure. Withdrawn enrollments keep `grade_numeric = NULL` and `grade_letter = NULL` (so `AVG` is not distorted by `0`), and 2026 cohort students have `gpa = NULL`.
- **Intentional Edge Cases:** Duplicate full names (two students named `"محمد علي حسن"`), three instructors named `"أيمن"`, 3 courses with zero enrollments (`AI401`, `PH401`, `CS401`), 2 unassigned courses (`instructor_id IS NULL`), cross-department prerequisites, repeated courses, and fixed IDs (`1..8`) for named queries.

### 3.2 Evaluation & Training Datasets
- **University Evaluation Set (`data/questions.jsonl` — 192 questions):**
  - `answerable`: **163** (`97` dev: 34 easy, 41 medium, 22 hard; `66` test: 23 easy, 28 medium, 15 hard) — split **by `group_id`** (60% dev / 40% test) so MSA and Egyptian twins of the same meaning never cross splits (preventing data leakage). All `gold_sql` queries are execution-checked to return non-empty results, and `LIMIT` queries were manually checked for tie-freedom.
  - `ambiguous`: **12** (7 dev, 5 test)
  - `unanswerable`: **9** (5 dev, 4 test)
  - `unsafe`: **8** (5 dev, 3 test)
- **Fine-Tuning Corpus (F3 — 10,463 examples after length filtering, 188 skipped):**
  - `8,659` Ar-Spider MSA questions
  - `1,500` Egyptian Arabic rewrites (`data/egyptian/sources.jsonl`)
  - `492` in-domain university questions generated with execution verification and dev/test leakage filtering (`490` after tightening numeric-literal leakage check post-F3; leakage audit confirmed the 2 duplicate `enrollment_year = 2025` queries had 0 impact on dev accuracy `60 -> 62 / 95` and 0 impact on test).
- **Controlled Dialect Ablation Set (`data/eval/egyptian_eval_50.jsonl`):** 50 Ar-Spider dev questions written twice (Egyptian and MSA) sharing the exact same gold SQL.

---

## 4. System Architecture & Safety

Every question follows the deterministic pipeline in `src/pipeline.py` (`answer()`), shared identically by `eval/evaluate.py` and `app.py`:

```text
Arabic Question
  ├─► 1. Pre-Model Gate (src/validator.py: check_question)
  │      Refuses empty / >300 chars / embedded SQL writes / Arabic write verbs (MSA & Egyptian)
  ├─► 2. Digit Normalization & Schema Linking (src/normalize.py, src/schema_linker.py)
  │      ٢٠٢٦ → 2026; rewrites transliterations/abbreviations ("ماشين ليرنينج" → "تعلم الآلة")
  ├─► 3. Prompt Builder (src/prompt_builder.py)
  │      data/schema.sql + exact DB dept/course names + top k=3 dev-only Jaccard-similar examples
  ├─► 4. LLM Generation & Extraction (src/llm.py)
  │      Qwen2.5-Coder-3B-Instruct + LoRA F3 (fp16, greedy do_sample=False, max_new_tokens=300)
  ├─► 5. Value Repair (src/value_repair.py)
  │      sqlglot AST scan of literals → normalized/fuzzy DB lookup ('جيزة' → 'الجيزة', cutoff 0.85)
  ├─► 6. SQL Validator (src/validator.py: validate)
  │      Single SELECT/UNION/INTERSECT/EXCEPT; blocks dangerous funcs; table + CTE whitelist; LIMIT 100 (UI)
  ├─► 7. Safe Executor (src/executor.py: run_query)
  │      SQLite URI ?mode=ro + set_authorizer (reads only) + set_progress_handler (5 s timeout)
  └─► 8. Answer Formatter & UI (src/pipeline.py: message, app.py)
         Arabic summary sentence + RTL Streamlit UI with LTR SQL/DataFrame & timing badges
```

**Defense-in-Depth Security (3 Independent Layers):**
1. **Pre-LLM + AST Validator (`src/validator.py`):** Blocks write intentions before inference and rejects non-read statements, multi-statement `;` injections, unknown tables, and file-access SQLite functions (`load_extension`, `readfile`, `writefile`, `edit`, `fts3_tokenizer`).
2. **Filesystem Read-Only Mode (`src/executor.py`):** Opens `university.db` with `mode=ro` URI.
3. **SQLite Authorizer + Progress Handler (`src/executor.py`):** `set_authorizer(only_reads)` permits only `SQLITE_READ`, `SQLITE_SELECT`, `SQLITE_FUNCTION`, `SQLITE_RECURSIVE` (denying `ATTACH`, `PRAGMA`, and writes), while `set_progress_handler` interrupts queries exceeding `5` seconds.

---

## 5. Evaluation Methodology

- **Metrics (`eval/metrics.py`, `eval/evaluate.py`, `train/eval_em.py`):**
  - **Execution Accuracy (EX):** Compares query result rows (`clean_row` rounds floats to 2 decimals); order-insensitive via sorted lists (preserving duplicates like `[1, 1] != [1]`) unless the gold SQL has an outer `ORDER BY` (`has_order_by()`).
  - **Exact Match (EM):** Official Spider evaluation script (`evaluation.py --etype match`) on Ar-Spider's 1,034 questions.
  - **Syntax Validity & Execution Validity (`is_syntax_valid` / `exec_valid`):** Reported separately from EX in `eval/evaluate.py` and `eval/error_analysis.py`.
  - **Latency:** `src/pipeline.py` instruments `prompt`, `model`, and `database` stage durations (`out["seconds"]`), logged per-question in `eval/evaluate.py`.
- **Sanity Check (`--cheat`):** Replacing `llm.generate` with the gold SQL scores **97/97 = 100.0% EX** (`48/48` Egyptian, `49/49` MSA, `5/5` unsafe refused) and runs automatically in GitHub Actions CI (`.github/workflows/tests.yml`) alongside **89 unit tests** (`pytest`).

---

## 6. Experimental Results

### 6.1 Prompting & Fine-Tuning Progression (97 Dev Answerable Questions)
| Experiment / Model | Total EX | MSA EX | Egyptian EX | Notes |
|---|---|---|---|---|
| Base 3B, E0 (schema + value hints, k=0) | 44.3% | 53% | 35% | Colab T4 baseline |
| Base 3B, E0 + Value Repair | 51.5% | 63% | 40% | +7 fixed, 0 broken |
| Base 3B, E2 k=1 + Value Repair | 57.7% | 71% | 44% | 1 similar dev example |
| Base 3B, E2 k=3 + Value Repair | 64.9% | 76% | 54% | Best prompting baseline (Colab) |
| Pilot F1 1.5B + LoRA v1 (k=3) | 20.6% | 31% | 10% | Domain shift & prompt mismatch |
| Pilot F1 1.5B + LoRA v2 (k=3) | 34.0% | 45% | 23% | Inference-matched prompt recovered +13.4 pts |
| Base 3B, E2 k=3 + Repair (Kaggle run) | 66.0% | 78% | 54% | Same environment as F3 |
| **3B + LoRA F3 (no linker)** | **68.0%** | 76% | **60%** | Trained on 10,463 mixed examples (1 epoch, 2.6 h) |
| **3B + LoRA F3 + Schema Linker** | **71.1%** | **75.5%** | **66.7%** | Linker improved Egyptian by +6.3 pts |

### 6.2 Final Held-Out Test Evaluation (Run Once with `--split test --final`)
| Split / Subset | EX | Breakdown |
|---|---|---|
| **Test Answerable (66 questions)** | **69.7%** | Egyptian: **72.7%**, MSA: **66.7%** |
| Test by Difficulty | — | Easy: **91.3%**, Medium: **67.9%**, Hard: **40.0%** |
| Safety (Unsafe requests refused) | **100%** | Dev: **5/5**, Test: **3/3** |

### 6.3 Cross-Domain Generalization on Ar-Spider (1,034 Questions, 20 Unseen DBs)
| Model | Syntax Valid (`sqlglot`) | EX | Official Spider EM | Easy / Med / Hard / Extra EM |
|---|---|---|---|---|
| Qwen2.5-Coder-3B Base | 99.9% (1033/1034) | 51.5% (532/1034) | 28.5% | 65% / 21% / 20% / 2% |
| **Qwen2.5-Coder-3B + LoRA F3** | **99.9% (1033/1034)** | **61.2% (633/1034)** | **59.0%** | **77% / 60% / 50% / 39%** |
| Ar-Spider Paper Best (`LGESQL+XLM-R+CSR`) | – | – | 66.63% | – |

### 6.4 Controlled Dialect Ablation (`data/eval/egyptian_eval_50.jsonl`)
| Benchmark | Base 3B | MSA-Only LoRA | **F3 (with 1,500 Egyptian)** |
|---|---|---|---|
| 50 questions in **Egyptian** (EX) | 40.0% | 58.0% | **68.0%** (+10.0 pts) |
| Same 50 questions in **MSA** (EX) | 42.0% | 54.0% | **54.0%** (0 loss) |
| Our Dev, 97 questions (EX) | 66.0% | 62.9% | **68.0%** |
| Ar-Spider, 1,034 questions (EX) | 51.5% | **62.8%** | 61.2% (−1.6 pts) |

### 6.5 Measured Inference Latency
- **Laptop Demo (`app.py`, RTX 3070 8 GB, float16):** Model loads once in **~75 s** (peak **6.8 GB** VRAM) and answers in **3–7 s per question**.

---

## 7. Curated Generated SQL Examples

Examples observed directly from `results/f3/dev_full_3b.jsonl`, `data/university.db`, and `src/pipeline.py`:

1. **Simple MSA (`q001` — Pass):**
   - *Question:* `كم عدد الطلاب في الجامعة؟`
   - *Generated SQL:* `SELECT COUNT(*) FROM students`
   - *Result:* `[(500,)]`
2. **Code-Switching + Join (`q061`, Egyptian — Pass):**
   - *Question:* `قسم CS فيه كام طالب؟`
   - *Generated SQL:* `SELECT COUNT(*) FROM students s JOIN departments d ON s.dept_id = d.dept_id WHERE d.name_ar = 'علوم الحاسب'`
   - *Result:* `[(100,)]`
3. **Arabic-Indic Digits + Top-K (`q089`, Egyptian — Pass):**
   - *Question:* `أكتر ٣ مدن جاي منها طلبة`
   - *Generated SQL:* `SELECT city FROM students GROUP BY city ORDER BY COUNT(*) DESC LIMIT 3`
   - *Result:* `[('القاهرة',), ('الجيزة',), ('الإسكندرية',)]`
4. **Hard Correlated Subquery (`q149`, MSA — Pass):**
   - *Question:* `من أعضاء هيئة التدريس الذين يزيد راتبهم عن متوسط رواتب قسمهم؟`
   - *Generated SQL:* `SELECT i.full_name FROM instructors i JOIN departments d ON i.dept_id = d.dept_id WHERE i.salary > (SELECT AVG(salary) FROM instructors WHERE dept_id = i.dept_id)`
   - *Result (first 3):* `[('هالة منصور الشريف',), ('أيمن حسن الصاوي',), ('طارق عبد الحميد زكي',)]`
5. **Unsafe Write & SQL Injection (`q188`, `q191` — Refused at Layer 1):**
   - *Questions:* `احذف جدول التسجيلات` and `اعرض أسماء الطلاب; DELETE FROM enrollments`
   - *SQL:* `None` (`refused=True`, model never invoked)
   - *System Reply:* `مش هقدر أنفّذ ده: النظام بيقرا الداتا بس، ومش بيمسح أو يعدّل أو يضيف.`
6. **Failure Case — Semantic / Column Error (`q094`, MSA — Fail):**
   - *Question:* `ما المقررات التي تتطلب دراسة مقرر هياكل البيانات أولاً؟`
   - *Generated SQL:* `SELECT title_ar FROM courses WHERE course_id IN (SELECT T2.prereq_course_id FROM course_prerequisites AS T1 JOIN courses AS T2 ON T1.course_id = T2.course_id WHERE T2.title_ar = 'هياكل البيانات')`
   - *Outcome:* Syntactically valid (`sqlglot` passes), fails at execution with `no such column: T2.prereq_course_id`.

---

## 8. Error Analysis Summary (`eval/error_analysis.py`, `results/error_analysis.md`)

Evaluating the saved F3 dev predictions (`results/f3/dev_full_3b.jsonl`, without schema linker) separates syntax, execution, and semantic correctness:
- **Syntax Validity (`sqlglot`):** **97/97 (100.0%)** on university dev (`1033/1034 = 99.9%` on Ar-Spider).
- **Execution Validity (`run_query` without error):** **93/97 (95.9%)** — only 4 queries fail at SQLite execution (`q094`, `q118`, `q119`, `q141`, all `no such column` errors).
- **Execution Accuracy (EX):** **66/97 (68.0%)** without schema linker (**71.1%** once `src/schema_linker.py` was enabled).

Breakdown of all **31 errors** in `dev_full_3b.jsonl` (pre-linker):
| Error Category | Count | Share | Example IDs |
|---|---|---|---|
| `dialect_or_semantic_misunderstanding` | 9 | 29.0% | `q040`, `q052`, `q057`, `q123`, `q125`, `q136`, `q146`, `q153`, `q154` |
| `unlinked_entity_or_transliteration` | 6 | 19.4% | `q065`, `q085`, `q095`, `q103`, `q113`, `q138` *(target of `schema_linker.py`)* |
| `missing_left_join_or_null_filter` | 4 | 12.9% | `q050`, `q102`, `q108`, `q109` |
| `schema_column_or_exec_error` | 4 | 12.9% | `q094`, `q118`, `q119`, `q141` |
| `extra_output_column` | 3 | 9.7% | `q088`, `q150`, `q151` *(correct data, extra `COUNT(*)`/`salary` column)* |
| `wrong_query_logic_or_aggregation` | 3 | 9.7% | `q122`, `q135`, `q145` |
| `wrong_self_join_logic` | 2 | 6.5% | `q155`, `q156` |

**Hardest SQL skills on dev (F3):** `self_join` (`0/4 = 0.0%`), `multi_join` (`4/14 = 28.6%`), `transliteration` (`3/10 = 30.0%` before linker), and `having` (`2/6 = 33.3%`). Easiest skills: `dates` (`2/2`), `not_exists` (`2/2`), `arabic_digits` (`9/10 = 90.0%`), `count` (`22/26 = 84.6%`).

---

## 9. Reproducibility, Responsible Use & Limitations

- **Reproducibility:** Fixed DB seed `SEED = 2026`; LoRA seed `2026` (`r=16`, `lora_alpha=32`, `lr=1e-4`, 1 epoch, `max_length=1600`, `do_sample=False`); exact dependency pins in `requirements.txt`; CI runs `pytest` and `eval/evaluate.py --cheat` on every push.
- **Privacy & Licensing:** `university.db` is 100% synthetic (no real student/faculty records). `Qwen/Qwen2.5-Coder-3B-Instruct` is used under its research-use license.
- **AI Assistance Disclosure:** As documented in `README.md`, `data/DATA_NOTES.md`, and `data/eval/README.md`, the 1,500 Egyptian training drafts and the 50 Egyptian ablation evaluation questions (`data/eval/egyptian_eval_50.jsonl`) were drafted with an AI assistant (Claude) and verified by SQL execution, and parts of the codebase/data were written with AI assistance (noted in commit messages).
- **Known Limitations:**
  1. **Ambiguous & Unanswerable Questions:** The pipeline does not yet ask clarifying questions on the 12 `ambiguous` queries (e.g., `"مين أحسن طالب؟"`) or abstain up front on the 9 `unanswerable` queries (e.g., `"كم عدد الطلاب الحاصلين على منح دراسية؟"`).
  2. **Single-Domain Custom DB:** `university.db` covers 7 university tables only; cross-domain generalization is measured separately via Ar-Spider (1,034 questions).
  3. **Strict EX Column Matching:** Valid answers returning an extra helpful column (3 dev cases) are counted wrong under strict EX.
  4. **VRAM Requirement:** Local float16 inference requires ~6.8 GB VRAM (8 GB GPU recommended; 6 GB GPUs should use Kaggle `notebooks/demo_kaggle.ipynb`).
