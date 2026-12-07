<p align="center">
  <img src="assets/bayan.svg" width="88" alt="Bayan logo">
</p>

<h1 align="center">Bayan (بيان)</h1>

<p align="center">
  Ask a university database in Arabic, <b>MSA or Egyptian</b>. Bayan writes the SQL, runs it read-only and shows the rows.
</p>

<p align="center">
  <img alt="tests" src="https://github.com/YusufAbozeid/nl2sql-arabic/actions/workflows/tests.yml/badge.svg">
  <img alt="python" src="https://img.shields.io/badge/python-3.12-2B4C9B">
  <img alt="model" src="https://img.shields.io/badge/model-Qwen2.5--Coder--3B%20%2B%20LoRA-2B4C9B">
  <img alt="DEPI" src="https://img.shields.io/badge/DEPI-2026-E0B04A">
</p>

<p align="center"><img src="assets/numbers.svg" alt="69.7% on the test set, 59.0% exact match on Ar-Spider, +10 points in Egyptian, 3B parameters" width="760"></p>

## One question, start to finish

```mermaid
flowchart LR
    A["مين اللي بيدرّس ماشين ليرنينج؟<br/><i>Who teaches machine learning?</i>"] --> B["مين اللي بيدرّس تعلم الآلة؟<br/><i>course name linked</i>"]
    B --> C["SELECT i.full_name<br/>FROM courses c JOIN instructors i …<br/>WHERE c.title_ar = 'تعلم الآلة'"]
    C --> D["the rows + one Arabic sentence"]
    classDef q fill:#F4F6F8,stroke:#B9C4D6,color:#18263A
    classDef sql fill:#18263A,stroke:#18263A,color:#F4F6F8
    classDef ok fill:#2B4C9B,stroke:#2B4C9B,color:#ffffff
    class A,B q
    class C sql
    class D ok
```

## What we add to Ar-Spider

Ar-Spider (Almohaimeed et al., 2024) is the Arabic Spider, **MSA only**. Its best result is **66.63% exact match** (a graph parser).

| | What | Result |
|---|---|---|
| **1. Egyptian Arabic** | 1,500 Egyptian rewrites of Ar-Spider questions (same SQL), trained with the 8,657 MSA ones. No published Arabic text-to-SQL work covers a dialect, as far as we know. | **+10 points** on Egyptian questions |
| **2. A small open model** | Qwen2.5-Coder-**3B** + LoRA: about 30M trainable parameters (1%), 2.6 h on one free Kaggle T4. | **59.0% EM** on all 1,034 Ar-Spider questions |
| **3. A full system** | Our own university database, schema linking for English and Egyptian names, three safety layers, evaluation harness, UI. | **69.7%** on the test set |

<p align="center"><img src="assets/ablation.svg" alt="Same 50 questions. In Egyptian: base 40%, without Egyptian data 58%, with it 68%. In MSA: 42%, 54%, 54%." width="760"></p>

The Egyptian data adds 10 points in Egyptian and costs nothing in MSA. The price: 1.6 points on Ar-Spider (62.8% → 61.2% EX), which is MSA only. [Details](docs/EXPERIMENTS.md#ablation-does-the-egyptian-data-help-notebooksablation_kaggleipynb).

## Architecture

One function, `answer()` in [`src/pipeline.py`](src/pipeline.py), runs every step. The evaluation calls the same function, so the demo behaves like the numbers.

```mermaid
flowchart TD
    Q(["Arabic question"]) --> C["Check the question<br/>validator.py"]
    C -- "delete / change / add" --> X(["refused, model never runs"])
    C --> L["Digits + schema linker<br/>٢٠٢٦ → 2026, ماشين ليرنينج‎ → ‎تعلم الآلة<br/>normalize.py, schema_linker.py"]
    L --> P["Prompt<br/>schema + real names + 3 most similar examples<br/>prompt_builder.py"]
    P --> M[["Qwen2.5-Coder-3B + our LoRA<br/>greedy decoding, llm.py"]]
    M --> R["Extract SQL + repair values<br/>llm.py, value_repair.py"]
    R --> V["Validate the SQL<br/>one SELECT, known tables, LIMIT 100<br/>validator.py"]
    V -- "anything else" --> X2(["rejected"])
    V --> E[("Read-only SQLite<br/>mode=ro + authorizer + 5 s<br/>executor.py")]
    E --> A(["Rows + Arabic sentence"])
    classDef model fill:#2B4C9B,stroke:#2B4C9B,color:#fff
    classDef guard fill:#FBF1DA,stroke:#E0B04A,color:#18263A
    classDef stop fill:#F4F6F8,stroke:#B9C4D6,color:#56657C
    class M model
    class C,V,E guard
    class X,X2 stop
```

**Safety:** the gold steps each block writes on their own, so a bug in one is caught by the next. Every request to change the data was refused (dev 5/5, test 3/3).

## Results

<p align="center"><img src="assets/results.svg" alt="Base model vs our system: university dev 66.0% to 71.1%, Ar-Spider execution 51.5% to 61.2%, Ar-Spider exact match 28.5% to 59.0%." width="760"></p>

| Full system, our university DB | Dev (97 q) | **Test (66 q, run once)** |
|---|---|---|
| 3B + LoRA | 68.0% | – |
| **3B + LoRA + schema linker** | **71.1%** | **69.7%** |

Test by difficulty: easy **91.3%**, medium **67.9%**, hard **40.0%**. By dialect: Egyptian 72.7%, MSA 66.7%.
EX = same rows as the gold query; EM = official Spider exact-match script. Every experiment: [docs/EXPERIMENTS.md](docs/EXPERIMENTS.md).

## Run it

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pytest                              # 83 tests, no GPU needed
python eval/evaluate.py --cheat     # checks the evaluation itself: must print 100%
streamlit run app.py                # the UI (needs the model, see below)
```

<details>
<summary><b>The demo UI on a laptop</b> (NVIDIA GPU with 8 GB)</summary>

1. `pip install "peft==0.21.2"` and a CUDA build of PyTorch.
2. Put the adapter in `models/adapter_full_3b/` (private Kaggle dataset `nl2sql-arabic-adapter-f3`, 120 MB, not in git).
3. `streamlit run app.py`, **once**: a second copy would not fit in 8 GB, and the app refuses to load in that case.
   The first start downloads Qwen2.5-Coder-3B-Instruct (~6 GB).

On an RTX 3070 Laptop: loads in ~75 s, at most 6.8 GB of GPU memory, 3–7 s per answer.
No laptop GPU: [docs/KAGGLE.md](docs/KAGGLE.md). CI runs `pytest` and the cheat check on every push.
</details>

<details>
<summary><b>Repository map</b></summary>

| Path | Contents |
|---|---|
| `src/` | The pipeline modules (one per step above) |
| `eval/` | `metrics.py`, `evaluate.py` |
| `train/` | Data preparation, LoRA training, Ar-Spider EX and EM evaluation, Kaggle scripts |
| `notebooks/` | `demo_kaggle`, `eval_kaggle`, `ablation_kaggle` |
| `data/` | `university.db`, `questions.jsonl` (192 questions), `glossary.json`, training and evaluation sets |
| `docs/` | `EXPERIMENTS.md`, `KAGGLE.md`, `TEAM_TASKS.md` |
| `tests/` | 9 test files, one per module |
</details>

## Limitations

| | |
|---|---|
| **Ambiguous questions** | "مين أحسن طالب؟" is answered anyway; Bayan does not ask a clarifying question yet. |
| **About 30% wrong** | So the SQL is always shown. Hard questions reach 40%. |
| **AI-assisted** | The Egyptian training and evaluation questions were drafted with an AI assistant and checked by running every SQL query. Parts of the code were written with an AI assistant (Claude); the commits say so. |
| **Licence** | Qwen2.5-Coder-3B allows research use only. |

## Team

| Part | Owner |
|---|---|
| SQL and database: validator, executor | Mostafa El-Sebaei |
| LLM, prompting, fine-tuning, pipeline | Yusuf Abozeid |
| Arabic: normalizer, glossary, schema linker | Ahmed Yasser |
| Evaluation and UI | Khaled |

<sub>DEPI 2026, Project 3: Natural Language to SQL.</sub>
