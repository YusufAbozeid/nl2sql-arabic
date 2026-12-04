#!/bin/bash
# The ablation that tests our main claim: does the Egyptian data help?
# We train the SAME model with the SAME settings as F3, only WITHOUT the 1,500 Egyptian questions
# ("MSA-only"), then ask both models the same questions in Egyptian and in MSA.
#   F3        = Ar-Spider MSA + 1,500 Egyptian + university   (already trained: input dataset)
#   MSA-only  = Ar-Spider MSA                  + university   (trained here, ~2.5 h)
# If the Egyptian data helps, F3 should beat MSA-only on the Egyptian questions,
# and should NOT be worse on the MSA questions.
set -e
export CUDA_VISIBLE_DEVICES=0
REPO=/tmp/nl2sql-arabic
OUT=/kaggle/working
DATA=/tmp/data
MODEL=Qwen/Qwen2.5-Coder-3B-Instruct
F3=/kaggle/input/datasets/yusufabozeid/nl2sql-arabic-adapter-f3/adapter_full_3b
[ -d $F3 ] || F3=/kaggle/input/nl2sql-arabic-adapter-f3/adapter_full_3b
EG=data/eval/egyptian_eval_50.jsonl
mkdir -p $DATA $OUT/results
cd $REPO

echo "== 1. install"
pip install -q "transformers==5.22.1" "trl==1.19.0" "peft==0.21.2" datasets sqlglot gdown
pip uninstall -y -q torchao || true
test -f $F3/adapter_config.json

echo "== 2. Ar-Spider"
gdown -q 18Pm3L8aqpOvrpqAmGmAI1zvLCJWD5wPz -O $DATA/Ar-Spider.zip
unzip -q $DATA/Ar-Spider.zip -d $DATA -x "__MACOSX/*"

echo "== 3. training file WITHOUT the Egyptian data (same seed and settings as F3)"
python train/prepare_data.py --ar-spider $DATA/Ar-Spider --out $DATA/train_msa.jsonl --university

echo "== 4. LoRA training, same settings as F3"
python -u train/finetune_lora.py --train $DATA/train_msa.jsonl --out $OUT/adapter_msa_3b \
    --model $MODEL --epochs 1 --lr 1e-4 --max-length 1600
rm -rf $OUT/adapter_msa_3b/checkpoint-*

echo "== 5. the same 50 questions, in Egyptian and in MSA, for base / MSA-only / F3"
S=$OUT/results/summary.txt
for field in egyptian msa; do
  python -u train/eval_ar_spider.py --ar-spider $DATA/Ar-Spider --model $MODEL --questions $EG --field $field \
      --out $OUT/results/eg50_${field}_base.jsonl | grep RESULT | tee -a $S
  python -u train/eval_ar_spider.py --ar-spider $DATA/Ar-Spider --model $MODEL --questions $EG --field $field \
      --adapter $OUT/adapter_msa_3b --out $OUT/results/eg50_${field}_msa.jsonl | grep RESULT | tee -a $S
  python -u train/eval_ar_spider.py --ar-spider $DATA/Ar-Spider --model $MODEL --questions $EG --field $field \
      --adapter $F3 --out $OUT/results/eg50_${field}_f3.jsonl | grep RESULT | tee -a $S
done

echo "== 6. MSA-only on our university dev (by dialect) and on all 1,034 Ar-Spider questions"
python -u train/eval_dev.py --model $MODEL --k 3 --adapter $OUT/adapter_msa_3b --out $OUT/results/dev_msa_3b.jsonl | tee -a $S
python -u train/eval_ar_spider.py --ar-spider $DATA/Ar-Spider --n 0 --model $MODEL --adapter $OUT/adapter_msa_3b \
    --out $OUT/results/ars_msa_3b.jsonl | grep RESULT | tee -a $S

echo "== done"
cat $S
