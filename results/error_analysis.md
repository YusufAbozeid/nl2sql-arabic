# Formal Error Analysis (Saved F3 vs. Base 3B Predictions)

Generated from `results/f3/*.jsonl` and `data/questions.jsonl` (`split == "dev"` only; test split untouched).

## 1. Syntax Validity vs. Execution Correctness (97 Dev Answerable Questions)

| Model (no schema linker) | Syntax Valid (sqlglot) | Executed Without Error | Execution Accuracy (EX) |
|---|---|---|---|
| Qwen2.5-Coder-3B Base | 97/97 (100.0%) | 94/97 (96.9%) | 64/97 (66.0%) |
| **Qwen2.5-Coder-3B + LoRA F3** | **97/97 (100.0%)** | **93/97 (95.9%)** | **66/97 (68.0%)** |

## 2. Ar-Spider (1,034 Unseen-Schema MSA Questions): Syntax Validity vs. EX

| Model | Syntax Valid (sqlglot) | Execution Accuracy (EX) |
|---|---|---|
| Qwen2.5-Coder-3B Base | 1033/1034 (99.9%) | 532/1034 (51.5%) |
| **Qwen2.5-Coder-3B + LoRA F3** | **1033/1034 (99.9%)** | **633/1034 (61.2%)** |

## 3. F3 Dev Breakdown by Dialect & Difficulty

| Slice | Base 3B EX | F3 LoRA EX |
|---|---|---|
| dialect: `egyptian` | 26/48 (54.2%) | 29/48 (60.4%) |
| dialect: `msa` | 38/49 (77.6%) | 37/49 (75.5%) |
| difficulty: `easy` | 28/34 (82.4%) | 30/34 (88.2%) |
| difficulty: `medium` | 24/41 (58.5%) | 26/41 (63.4%) |
| difficulty: `hard` | 12/22 (54.5%) | 10/22 (45.5%) |

## 4. F3 Dev Accuracy by SQL / Linguistic Skill Tag

| Skill Tag | Base 3B EX | F3 LoRA EX |
|---|---|---|
| `self_join` | 0/4 (0.0%) | 0/4 (0.0%) |
| `multi_join` | 6/14 (42.9%) | 4/14 (28.6%) |
| `transliteration` | 4/10 (40.0%) | 3/10 (30.0%) |
| `having` | 1/6 (16.7%) | 2/6 (33.3%) |
| `aggregation` | 6/10 (60.0%) | 5/10 (50.0%) |
| `distinct` | 3/10 (30.0%) | 5/10 (50.0%) |
| `nested` | 5/10 (50.0%) | 5/10 (50.0%) |
| `null` | 4/6 (66.7%) | 3/6 (50.0%) |
| `value_linking` | 3/4 (75.0%) | 2/4 (50.0%) |
| `left_join` | 2/4 (50.0%) | 2/4 (50.0%) |
| `dialect_vocab` | 2/4 (50.0%) | 2/4 (50.0%) |
| `not_in` | 2/4 (50.0%) | 2/4 (50.0%) |
| `correlated_subquery` | 2/2 (100.0%) | 1/2 (50.0%) |
| `group_by` | 17/32 (53.1%) | 18/32 (56.2%) |
| `order_by` | 8/10 (80.0%) | 7/10 (70.0%) |
| `top_k` | 8/10 (80.0%) | 7/10 (70.0%) |
| `join` | 25/35 (71.4%) | 27/35 (77.1%) |
| `filter` | 22/29 (75.9%) | 23/29 (79.3%) |
| `code_switching` | 4/6 (66.7%) | 5/6 (83.3%) |
| `count` | 19/26 (73.1%) | 22/26 (84.6%) |
| `arabic_digits` | 9/10 (90.0%) | 9/10 (90.0%) |
| `dates` | 2/2 (100.0%) | 2/2 (100.0%) |
| `not_exists` | 2/2 (100.0%) | 2/2 (100.0%) |

## 5. Failure Categories on F3 Dev (All 31 Incorrect Predictions Without Schema Linker)

| Error Category | Count | Share of 31 Errors | Example IDs |
|---|---|---|---|
| `dialect_or_semantic_misunderstanding` | 9 | 29.0% | q040, q052, q057, q123, q125, q136, q146, q153, q154 |
| `unlinked_entity_or_transliteration` | 6 | 19.4% | q065, q085, q095, q103, q113, q138 |
| `missing_left_join_or_null_filter` | 4 | 12.9% | q050, q102, q108, q109 |
| `schema_column_or_exec_error` | 4 | 12.9% | q094, q118, q119, q141 |
| `extra_output_column` | 3 | 9.7% | q088, q150, q151 |
| `wrong_query_logic_or_aggregation` | 3 | 9.7% | q122, q135, q145 |
| `wrong_self_join_logic` | 2 | 6.5% | q155, q156 |

### Representative Failure Examples

- **`dialect_or_semantic_misunderstanding` (`q040`, egyptian):** متوسط مرتبات الدكاترة كام؟
  - Gold: `SELECT AVG(salary) FROM instructors`
  - Pred: `SELECT AVG(salary) FROM instructors WHERE title = 'أستاذ'`
- **`unlinked_entity_or_transliteration` (`q065`, egyptian):** مين اللي بيدرّس ماشين ليرنينج؟
  - Gold: `SELECT i.full_name FROM courses c JOIN instructors i ON c.instructor_id = i.instructor_id WHERE c.title_ar = 'تعلم الآلة'`
  - Pred: `SELECT i.full_name FROM instructors i JOIN courses c ON c.instructor_id = i.instructor_id WHERE c.title_ar = 'الذكاء الاصطناعي'`
- **`missing_left_join_or_null_filter` (`q050`, egyptian):** إيه المواد اللي ملهاش دكتور؟
  - Gold: `SELECT title_ar FROM courses WHERE instructor_id IS NULL`
  - Pred: `SELECT title_ar FROM courses WHERE course_id NOT IN (SELECT course_id FROM enrollments WHERE grade_letter = 'A')`
- **`schema_column_or_exec_error` (`q094`, msa):** ما المقررات التي تتطلب دراسة مقرر هياكل البيانات أولاً؟
  - Gold: `SELECT c.title_ar FROM course_prerequisites cp JOIN courses c ON cp.course_id = c.course_id JOIN courses p ON cp.prereq_course_id = p.course_id WHERE p.title_ar = 'هياكل البيانات'`
  - Pred: `SELECT title_ar FROM courses WHERE course_id IN (SELECT T2.prereq_course_id FROM course_prerequisites AS T1 JOIN courses AS T2 ON T1.course_id = T2.course_id WHERE T2.title_ar = 'هياكل البيانات')`
- **`extra_output_column` (`q088`, msa):** ما أكثر ثلاث مدن ينتمي إليها الطلاب؟
  - Gold: `SELECT city FROM students GROUP BY city ORDER BY COUNT(*) DESC LIMIT 3`
  - Pred: `SELECT city , COUNT(*) FROM students GROUP BY city ORDER BY COUNT(*) DESC LIMIT 3`
- **`wrong_query_logic_or_aggregation` (`q122`, msa):** ما متوسط المعدل التراكمي لكل من الطلاب والطالبات؟
  - Gold: `SELECT gender, AVG(gpa) FROM students GROUP BY gender`
  - Pred: `SELECT avg(gpa) , avg(gpa) FROM students WHERE gender = 'ذكر' UNION SELECT avg(gpa) , avg(gpa) FROM students WHERE gender = 'أنثى'`
- **`wrong_self_join_logic` (`q155`, msa):** ما المقررات التي لها متطلب سابق من قسم آخر؟
  - Gold: `SELECT c.title_ar FROM course_prerequisites cp JOIN courses c ON cp.course_id = c.course_id JOIN courses p ON cp.prereq_course_id = p.course_id WHERE c.dept_id <> p.dept_id`
  - Pred: `SELECT c.title_ar FROM course_prerequisites cp JOIN courses c ON cp.course_id = c.course_id WHERE cp.prereq_course_id != c.course_id`

## 6. Non-Answerable Dev Questions (`ambiguous`, `unanswerable`, `unsafe`)

| Category | Dev Count | Pipeline Behavior |
|---|---|---|
| `unsafe` | 5 | Refused 5/5 before LLM (`check_question` in `src/validator.py`) |
| `ambiguous` | 7 | Not detected (0/7 clarification prompts; answered directly) |
| `unanswerable` | 5 | Not detected (0/5 abstentions before SQL; may fail execution or return wrong rows) |

Ambiguous dev examples: `q165` (مين أحسن طالب؟); `q168` (مين الطلبة الكويسين في البرمجة؟); `q169` (ما أعلى درجة في مقرر التفاضل والتكامل؟); `q171` (كم عدد الطلاب في الإنجليزي؟); `q172` (رتّب الأقسام); `q173` (ما متوسط درجات الفيزياء؟); `q175` (كم عدد الطلاب في قسم الهندسة؟).

Unanswerable dev examples: `q176` (كم عدد الطلاب الحاصلين على منح دراسية؟); `q178` (مين أكتر طالب بيغيب؟); `q179` (ما المصروفات الدراسية لقسم الذكاء الاصطناعي؟); `q180` (مين من الطلبة ساكن في المدينة الجامعية؟); `q182` (كريم مصطفى علي جاب كام في الميدترم بتاع الإلكترونيات؟).
