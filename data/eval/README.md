# Egyptian evaluation questions

`egyptian_eval_50.jsonl`: 50 questions from Ar-Spider's **evaluation** set (`Ar_dev_spider.json`), rewritten in
Egyptian Arabic. Same databases and same gold SQL; only the wording changes. Each row also keeps the MSA wording
(`msa`), so the same 50 questions can be asked in both dialects.

**Written by AI (Claude), not by a human** (`written_by` field). Every gold query was executed and returns rows.
The same AI wrote the Egyptian training drafts, so these 50 may be closer to the training style than human-written
questions; report them as AI-written.

Used by `train/kaggle_ablation.sh` to compare the model trained with and without the Egyptian data.
