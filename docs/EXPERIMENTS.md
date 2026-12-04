# Experiment log

All numbers are **execution accuracy on our 97 answerable dev questions** (49 MSA, 48 Egyptian), run on a Colab T4.
The test split has not been touched.

## Prompting experiments (Qwen2.5-Coder-3B-Instruct, no training)

| # | Setting | Total | MSA | Egyptian | Notes |
|---|---|---|---|---|---|
| E0 | schema + real dept/course names, 0 examples | 44.3% | 53% | 35% | first baseline |
| E0+R | E0 + value repair | 51.5% | 63% | 40% | 7 fixed, 0 broken |
| E2 k=1 | 1 similar example + repair | 57.7% | 71% | 44% | |
| E2 k=3 | 3 similar examples + repair | **64.9%** | **76%** | **54%** | best so far |

Earlier finding: the *first-N* dev examples (unrelated to the question) made department questions drop to 0. Example choice matters.

## Fine-tuning pilot F1 (Qwen2.5-Coder-1.5B-Instruct + LoRA)

Training:
- 2,000 random Ar-Spider train questions (MSA only), 1 epoch, 124 updates, 12.5 minutes.
- LoRA r=16, alpha=32, all attention + MLP projections, lr 2e-4, cosine schedule.
- Loss went from 0.48 to about 0.24.

All rows use value repair.

| Model | k=0 | k=3 |
|---|---|---|
| F0 base 1.5B | 23.7% (MSA 35%, Egy 12%) | 45.4% (MSA 55%, Egy 35%) |
| F1 1.5B + LoRA | 13.4% (MSA 18%, Egy 8%) | 20.6% (MSA 31%, Egy 10%) |

**Fine-tuning made it worse.** It is the same model and the same prompts, so the drop comes from the training data. Comparing the two models' SQL on the same questions (27 questions the base got right and F1 got wrong):

1. **It translates values to English.** For example `city = "Alexandria"` instead of `'الإسكندرية'`, and `"Cairo"` instead of `'القاهرة'`. In Ar-Spider the questions are Arabic but the database values are English, so the model learned "translate the name". Our database stores Arabic values.
2. **It writes Spider's SQL style.** That means `"double quotes"` for strings (26 queries, base: 0) and T1/T2/T3 aliases with extra joins. This gives 25 SQL errors (base: 12), 9 of them `no such column: t3.full_name`.
3. **Prompt format mismatch.** Training prompts had only the schema. At inference we also add real value names and 3 examples, which the model never saw during training.

## F1 v2: same data, trained in the inference prompt format

Changes from v1, with the same 2,000 questions so that only the format changes:
- **Value hints in every training prompt.** Real values of the filtered column are read from the Spider `.sqlite` files and shuffled with other values. When the question needs no value, a random unneeded value line is added, because inference always sends hints.
- **0–3 similar examples** from the same database in the prompt, built with `prompt_builder.build_prompt`.
- **Gold strings in single quotes.**
- **lr 1e-4** (v1 used 2e-4).

Training data: 1,961 examples (39 skipped as too long), 15 minutes. Loss went from 0.30 to 0.16.

| Model | k=0 | k=3 |
|---|---|---|
| F0 base 1.5B | 23.7% | **45.4%** |
| F1 v1 | 13.4% | 20.6% |
| **F1 v2** | 19.6% (MSA 24%, Egy 15%) | 34.0% (MSA 45%, Egy 23%) |

**Matching the training format to inference recovered +13 points over v1, but v2 is still 11 points below the untrained model.**

## Ar-Spider evaluation set (where Spider training *should* help)

Setup (`train/eval_ar_spider.py`):
- 300 random questions from `Ar_dev_spider.json`, seed 2026, the same questions for every model.
- These 20 databases are not in the training data.
- Prompt is schema + question only, with no hints and no examples, because at test time we can't look up English values from an Arabic question.
- Metric is execution accuracy (EX). All 300 gold queries were checked to run.

| Model | EX | SQL errors |
|---|---|---|
| Qwen2.5-Coder-1.5B base | 31.7% (95/300) | 96 |
| + LoRA v1 | **40.7%** (122/300) | 71 |
| + LoRA v2 | **40.7%** (122/300) | 69 |

**On Spider-style databases, fine-tuning helps: +9 points and about 26 fewer broken queries.**

So the same adapters that help on Ar-Spider (+9) hurt on our university database (−11 to −25). That is **domain shift**: the model learns the databases, value language (English) and SQL style it is trained on.

Not comparable to the paper's 66.63%:
- The paper uses **exact match**, not EX.
- It evaluates on all 1,034 questions, not 300.
- It uses graph-based parsers trained on all 8,657 training questions. Our pilot used 2,000 questions, 1 epoch, a 1.5B model.

## F3: 3B + LoRA on all data (Ar-Spider + Egyptian + in-domain university)

Run on Kaggle (T4, "Save & Run All" background run, `train/kaggle_run.sh`, 3.8 h in total).

Training data (`prepare_data.py --egyptian --university`): **10,463 examples**.
- 8,659 Ar-Spider MSA questions
- 1,500 Egyptian rewrites
- 492 in-domain university questions from `make_train_university.py`. Gold SQL is checked by execution, and questions that leak dev/test are dropped.
- 188 were skipped as too long.

Settings: Qwen2.5-Coder-3B-Instruct, LoRA r=16, alpha=32, lr 1e-4, 1 epoch, max length 1600. That is 654 updates in 2.6 h. Loss went from 0.26 to about 0.09.

**Our dev (97 answerable questions, E2 k=3 + value repair):**

| Model | Total | MSA | Egyptian | SQL errors |
|---|---|---|---|---|
| 3B base (same run, same machine) | 66.0% (64/97) | 78% | 54% | 3 |
| **3B + LoRA F3** | **68.0%** (66/97) | 76% | **60%** | 4 |

**Ar-Spider evaluation set, all 1,034 questions (schema + question only, EX):**

| Model | EX | SQL errors |
|---|---|---|
| 3B base | 51.5% (532/1034) | 157 |
| **3B + LoRA F3** | **61.2%** (633/1034) | 97 |

What changed compared with F1:
- **For the first time, training helps on our database instead of hurting it** (+2 overall). The gain is in Egyptian (+6 points), and MSA lost one question. The in-domain questions taught the model our Arabic values and SQL style, so the domain-shift damage from F1 (−11 to −25) is gone.
- On Ar-Spider, training gives **+9.7 points** and 60 fewer broken queries.
- The base model scored 66.0% here and 64.9% in the Colab run. That is a one-question difference, probably from different library versions and GPU. For that reason both rows of the table come from the same Kaggle run.
- With only 97 questions, ±2 questions is within noise. The Egyptian gain is the clearer signal.
- **A leak found after F3:**
  - What leaked: 2 of the 492 university training questions (tu0344, tu0371) had exactly the same SQL as dev q019/q020 (`enrollment_year = 2025`). The guard only compared string values, and this template uses a number.
  - Effect on the result: none. The base model already answered q019/q020 correctly, so without them the result is still 60 → 62 out of 95.
  - The test split was not affected.
  - The generator now also drops any query identical to a dev/test gold query. The data is now 490 questions, and the next training run will use them.

### Exact match (EM), the paper's metric

We scored the same prediction files with the **official Spider evaluator** (`evaluation.py --etype match` from github.com/taoyds/test-suite-sql-eval), using `train/eval_em.py`. As a check, gold used as the prediction scores 100%.

| Model | EM | easy (248) | medium (446) | hard (174) | extra (166) |
|---|---|---|---|---|---|
| 3B base | 28.5% | 65% | 21% | 20% | 2% |
| **3B + LoRA F3** | **59.0%** | 77% | 60% | 50% | 39% |
| Ar-Spider paper, best (graph parser) | 66.63% | | | | |

- Training doubles EM (+30.5). EX only rose by 9.7, because the base model often writes *correct but differently structured* SQL. EX counts that, but EM does not. Training taught it Spider's SQL style.
- **We are 7.6 points below the paper's best**, with a general 3B model, 1 epoch of LoRA, a schema-only prompt and no schema linking.

## Full system: schema linker, validator, final test (eval/evaluate.py)
The complete pipeline (`src/pipeline.py`): question check → digits + schema linker → prompt (E2 k=3) → 3B + LoRA F3 →
value repair → validator → read-only executor. Run on Kaggle with `notebooks/eval_kaggle.ipynb`.
Rows are compared in order only when the gold SQL has an outer ORDER BY (otherwise as a multiset).

| Setting | Dev EX (97) | Egyptian | MSA |
|---|---|---|---|
| F3, no linker | 68.0% | 60.4% | 75.5% |
| **F3 + schema linker** | **71.1%** | **66.7%** | 75.5% |

The linker was chosen on dev. Then the **test split was run once**:

| Final | Test EX (66) | Egyptian | MSA | easy | medium | hard |
|---|---|---|---|---|---|---|
| F3 + schema linker | **69.7%** | 72.7% | 66.7% | 91.3% | 67.9% | 40.0% |

- The linker gained 3 dev questions (net), all on the Egyptian side, where English course names appear ("ماشين ليرنينج", "IS", "NLP").
  The glossary covers all 54 courses and 8 departments, not only the names seen in dev; still, we built it after
  reading the dev errors, so the dev gain is slightly optimistic. The test number is the honest one.
- Safety: requests to change data refused 5/5 (dev) and 3/3 (test). Ambiguous and unanswerable questions: not detected.
- Test is small (66 questions: one question = 1.5 points), so Egyptian 72.7% vs MSA 66.7% on test is within noise.

## Ablation: does the Egyptian data help? (notebooks/ablation_kaggle.ipynb)
Same training as F3 (same seed, settings, Ar-Spider and university data), **without** the 1,500 Egyptian questions
("MSA-only"). Evaluated on the same 50 questions written twice, in Egyptian and in MSA (`data/eval/egyptian_eval_50.jsonl`,
same gold SQL), on our dev set, and on all 1,034 Ar-Spider questions. Greedy decoding, so each number is one deterministic run.

| | Base 3B | MSA-only LoRA | **F3 (with Egyptian)** |
|---|---|---|---|
| 50 questions in **Egyptian** (EX) | 40.0% | 58.0% | **68.0%** |
| The same 50 in **MSA** (EX) | 42.0% | 54.0% | **54.0%** |
| Our dev, 97 (EX) | 66.0% (Egyptian 54%) | 62.9% (Egyptian 54%, MSA 71%) | **68.0%** (Egyptian 60%, MSA 76%) |
| Ar-Spider 1,034 (EX) | 51.5% | **62.8%** | 61.2% |

- **The Egyptian data adds 10 points on Egyptian questions** (58 → 68%) and changes nothing on the same questions in MSA (54 = 54%).
  On our dev set it adds 6 points on Egyptian and 5 points on MSA.
- **Cost:** 1.6 points on Ar-Spider (62.8 → 61.2%), whose questions are all MSA on other databases. We think part of the
  training budget went to Egyptian questions instead of Ar-Spider style; we did not test this further.
- 50 questions are few (one question = 2 points), so 68 vs 58% is a clear signal, not a precise size.

## Conclusions so far

1. **Training format matters.** The same 2,000 questions gave 20.6% (v1) or 34.0% (v2) depending only on how the prompt was built.
2. **Spider-only training does not help on our database.** Spider/Ar-Spider has different databases, English values and its own SQL style. The base Instruct model, given good prompting (hints + similar examples + value repair), already does better on *our* domain.
3. Before F3, the best system for our database was prompting, not training (3B + E2 k=3 + value repair = 64.9%).
4. **In-domain data changes this.** With F3 (Ar-Spider + Egyptian + 492 university questions), the best system is **3B + LoRA F3 + E2 k=3 + value repair = 68.0%** (Egyptian 60%). It reaches 61.2% EX and **59.0% EM** on all of Ar-Spider. The paper's best is 66.63% EM.
5. **The Egyptian data is what makes Egyptian work:** +10 points on the same 50 questions in Egyptian, no loss on them in MSA, 1.6 points less on Ar-Spider (ablation above).

## Next options

- ~~Evaluate on Ar-Spider~~ (done above: +9 points there).
- Scale the Ar-Spider training: all 8,657 questions, 3B model. Then evaluate on all 1,034 with the official exact-match script, so the comparison with the paper is fair.
- **In-domain training data:** several hundred extra questions on our university database with gold SQL checked by execution. These must be kept separate from the dev/test questions. Mix them with Ar-Spider so the model learns our database and our value style.
- Add the reviewed Egyptian questions (F2) once the team review is done.
