#!/bin/bash
# One full experiment on Kaggle, meant for "Save Version -> Save & Run All (Commit)".
# That mode runs in the background (up to 12 h) even if the laptop is closed, and keeps
# everything written to /kaggle/working as the notebook's output.
#
# Steps: install -> Ar-Spider -> training file -> LoRA on 3B -> evaluation
#        (adapter and base model, on all 1,034 Ar-Spider questions and on our 97 dev questions)
#
# The repo must already be cloned to /tmp/nl2sql-arabic (see the notebook cell in docs/KAGGLE.md).
set -e
export CUDA_VISIBLE_DEVICES=0   # Kaggle gives 2 x T4; one is enough, and it avoids splitting the model across both
REPO=/tmp/nl2sql-arabic
OUT=/kaggle/working
DATA=/tmp/data
MODEL=Qwen/Qwen2.5-Coder-3B-Instruct
mkdir -p $DATA $OUT/results
cd $REPO

echo "== 1. install (same versions that worked on Colab)"
pip install -q "transformers==5.22.1" "trl==1.19.0" "peft==0.21.2" datasets sqlglot gdown
pip uninstall -y -q torchao || true   # old torchao breaks peft's import; peft works without it
nvidia-smi --query-gpu=name,memory.total --format=csv

echo "== 2. Ar-Spider (the Egyptian file was already fetched by the notebook cell)"
gdown -q 18Pm3L8aqpOvrpqAmGmAI1zvLCJWD5wPz -O $DATA/Ar-Spider.zip
unzip -q $DATA/Ar-Spider.zip -d $DATA -x "__MACOSX/*"
test -f data/egyptian/sources.jsonl

echo "== 3. training file"
python train/prepare_data.py --ar-spider $DATA/Ar-Spider --out $DATA/train_full.jsonl --egyptian --university

echo "== 4. LoRA training (about 2.5 h)"
python -u train/finetune_lora.py --train $DATA/train_full.jsonl --out $OUT/adapter_full_3b \
    --model $MODEL --epochs 1 --lr 1e-4 --max-length 1600

echo "== 5. evaluation"
python -u train/eval_dev.py --model $MODEL --k 3 --adapter $OUT/adapter_full_3b --out $OUT/results/dev_full_3b.jsonl | tee -a $OUT/results/summary.txt
python -u train/eval_dev.py --model $MODEL --k 3 --out $OUT/results/dev_base_3b.jsonl | tee -a $OUT/results/summary.txt
python -u train/eval_ar_spider.py --ar-spider $DATA/Ar-Spider --n 0 --model $MODEL --adapter $OUT/adapter_full_3b \
    --out $OUT/results/ars_full_3b.jsonl | tee -a $OUT/results/summary.txt
python -u train/eval_ar_spider.py --ar-spider $DATA/Ar-Spider --n 0 --model $MODEL \
    --out $OUT/results/ars_base_3b.jsonl | tee -a $OUT/results/summary.txt

# checkpoints were only needed while training
rm -rf $OUT/adapter_full_3b/checkpoint-*
echo "== done"
grep RESULT $OUT/results/summary.txt
