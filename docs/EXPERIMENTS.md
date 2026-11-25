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

## Next: F1 v2 (planned)

- Add **real value hints** to the training prompts, read from each Spider database. The model then learns to *copy* values from the hints instead of translating.
- Convert gold SQL strings to single quotes.
- Train with the **same prompt format as inference**: hints + similar examples from the same database.
- Lower learning rate (1e-4) to reduce forgetting.
- Then add the reviewed Egyptian questions (F2).
