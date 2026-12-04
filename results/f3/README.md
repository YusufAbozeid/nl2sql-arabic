# F3 results (3B + LoRA on Ar-Spider + Egyptian + university data)

Outputs of the Kaggle run of `train/kaggle_run.sh` (notebook version 374246308). The numbers are explained in `docs/EXPERIMENTS.md` (section F3).

| File | What it is |
|---|---|
| `summary.txt` | the RESULT lines printed by the run |
| `dev_full_3b.jsonl` / `dev_base_3b.jsonl` | predictions on our 97 dev questions, with LoRA / base model |
| `ars_full_3b.jsonl` / `ars_base_3b.jsonl` | predictions on all 1,034 Ar-Spider evaluation questions |

Each line has the question, the gold SQL, the predicted SQL and `ok` (execution match).

To recompute exact match (no GPU needed):

    python train/eval_em.py --preds results/f3/ars_full_3b.jsonl --ar-spider <Ar-Spider folder> --evaluator <test-suite-sql-eval folder>

The trained adapter itself (120 MB) is too big for git. It is kept as a private Kaggle dataset, `yusufabozeid/nl2sql-arabic-adapter-f3`, with the folders `adapter_full_3b/` and `results/`. In a Kaggle notebook: Add Input → Your Work → this dataset. It is then readable under `/kaggle/input/datasets/yusufabozeid/nl2sql-arabic-adapter-f3/`.
