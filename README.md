# Bayan (بيان): ask a university database in Arabic, MSA or Egyptian

**Bayan** (بيان, "data" and "a clear statement") answers questions in Modern Standard Arabic **or Egyptian Arabic**: it writes the SQL, runs it read-only, and shows the rows.

```
"مين اللي بيدرّس ماشين ليرنينج؟"
  → understood as: "مين اللي بيدرّس تعلم الآلة؟"
  → SELECT i.full_name FROM courses c JOIN instructors i ON c.instructor_id = i.instructor_id WHERE c.title_ar = 'تعلم الآلة'
  → the rows
```

## What we add to the Ar-Spider paper
Ar-Spider (Almohaimeed et al., 2024) is the Arabic version of Spider, in **Modern Standard Arabic only**.
Its best result is **66.63% exact match** with large models.

1. **Egyptian Arabic.** We wrote 1,500 Egyptian versions of Ar-Spider training questions (same SQL) and trained on
   them together with the 8,657 MSA questions. As far as we know, no published Arabic text-to-SQL work covers a dialect.
2. **A small open model.** Qwen2.5-Coder-**3B** with LoRA (about 30M trainable parameters, 1% of the model), trained on one free Kaggle T4 GPU
   in 2.6 hours. It reaches **59.0% exact match** on all 1,034 Ar-Spider evaluation questions (61.2% execution accuracy),
   against 51.5% execution accuracy for the same model without our training.
3. **A full system, not only a model:** our own university database, schema linking for English/Egyptian course names,
   a validator and two more safety layers, an evaluation harness and a UI.

**Does the Egyptian data itself help?** We trained the same model again **without** it and asked both models the same
50 questions, once in Egyptian and once in MSA:

| Same 50 questions | Base 3B | Trained without Egyptian | **Trained with Egyptian (ours)** |
|---|---|---|---|
| asked in Egyptian | 40% | 58% | **68%** |
| asked in MSA | 42% | 54% | **54%** |

+10 points in Egyptian, nothing lost in MSA. The price: 1.6 points less on Ar-Spider (62.8% → 61.2% EX), which is MSA only.
Details: [docs/EXPERIMENTS.md](docs/EXPERIMENTS.md#ablation-does-the-egyptian-data-help-notebooksablation_kaggleipynb).

## Architecture
```
question
  → check_question       refuse "delete / change / add ..." requests, empty or very long input   src/validator.py
  → digits + linker      ٢٠٢٦ → 2026, "ماشين ليرنينج" → "تعلم الآلة"                          src/normalize.py, src/schema_linker.py
  → prompt               schema + real department/course names + 3 most similar examples          src/prompt_builder.py
  → model                Qwen2.5-Coder-3B-Instruct + our LoRA adapter, greedy decoding            src/llm.py
  → extract + repair     keep only the SQL; fix values that are not in the database ('جيزة')      src/llm.py, src/value_repair.py
  → validate             one SELECT / UNION only, known tables only, no file functions, LIMIT 100 src/validator.py
  → execute              read-only file (mode=ro) + SQLite authorizer (reads only) + 5 s timeout  src/executor.py
  → answer               rows + one clear Arabic sentence                                          src/pipeline.py
```
**Safety in three independent layers:** the validator, the read-only database file, and the SQLite authorizer.
Each one alone blocks writes; a bug in one is caught by the next.

## Results
| | Our university DB (97 dev questions, EX) | Ar-Spider 1,034 (EX) | Ar-Spider 1,034 (EM) |
|---|---|---|---|
| Qwen2.5-Coder-3B, no training | 66.0% (MSA 78%, Egyptian 54%) | 51.5% | – |
| **+ our LoRA (MSA + Egyptian + university)** | **68.0%** (MSA 76%, Egyptian 60%) | **61.2%** | **59.0%** |
| Ar-Spider paper, best | – | – | 66.63% |

EX = execution accuracy (same rows as the gold query). EM = official Spider exact-match script.
Full details: [docs/EXPERIMENTS.md](docs/EXPERIMENTS.md).

### The full system (eval/evaluate.py, `notebooks/eval_kaggle.ipynb`)
The whole pipeline above, on our university database. The schema linker was kept because it was better **on dev**;
only then was the test split run, **once**.

| | Dev, 97 questions | **Test, 66 questions (final)** |
|---|---|---|
| 3B + LoRA, no schema linker | 68.0% (Egyptian 60.4%, MSA 75.5%) | – |
| **3B + LoRA + schema linker** | **71.1%** (Egyptian 66.7%, MSA 75.5%) | **69.7%** (Egyptian 72.7%, MSA 66.7%) |

- The linker only changes questions with English or Egyptian course names, so MSA stays the same and Egyptian rises by 6.3 points.
- By difficulty on test: easy 91.3%, medium 67.9%, hard 40.0%.
- **Safety:** every request to change the data was refused (dev 5/5, test 3/3).
- Ambiguous (dev 7, test 5) and unanswerable (dev 5, test 4) questions are not detected; see Limitations.
- The test split was opened only for this one run.

## Run it
```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pytest                                   # 81 tests, no GPU needed
python eval/evaluate.py --cheat          # checks the evaluation itself: must print 100%
```
**The demo UI on a laptop** (NVIDIA GPU with 8 GB, e.g. RTX 3070):
1. `pip install "peft==0.21.2"` and a CUDA build of PyTorch.
2. Put the adapter in `models/adapter_full_3b/` (download the private Kaggle dataset `nl2sql-arabic-adapter-f3`;
   `models/` is not in git because the weights are 120 MB).
3. `streamlit run app.py`. The first start downloads the base model Qwen2.5-Coder-3B-Instruct (~6 GB) once.

Measured on an RTX 3070 Laptop (8 GB): the model loads in about 75 s, uses 6.8 GB of GPU memory at most,
and answers in 3–7 s per question.

On Kaggle (no laptop GPU): see [docs/KAGGLE.md](docs/KAGGLE.md).

**CI:** GitHub Actions runs `pytest` and the evaluation sanity check on every push (`.github/workflows/tests.yml`).
- Live demo: `notebooks/demo_kaggle.ipynb` · UI: `streamlit run app.py`
- Final evaluation: `notebooks/eval_kaggle.ipynb` · Egyptian ablation: `notebooks/ablation_kaggle.ipynb`

## Limitations (honest list)
- Ambiguous questions ("مين أحسن طالب؟") and questions about data we don't have are answered anyway, or end in
  "I can't answer this from the data"; the system does not ask a clarifying question.
- The 1,500 Egyptian training questions and the 50 Egyptian evaluation questions were drafted with an AI assistant
  and checked by executing every SQL query; part of the review was also done with AI (marked `AI (Claude)` in the files).
- Qwen2.5-Coder-3B's license allows research use only.

## Team
| Part | Owner |
|---|---|
| SQL & database: validator, executor | Mostafa El-Sebaei |
| LLM, prompting, fine-tuning, pipeline | Yusuf Abozeid |
| Arabic: normalizer, glossary, schema linker | Ahmed Yasser |
| Evaluation & UI | Khaled |

Parts of the code and data were written with the help of an AI assistant (Claude); the commits say so.
