"""
LoRA fine-tuning of Qwen2.5-Coder on our text-to-SQL data (runs on a Colab T4).

LoRA: the base model stays frozen. Small extra matrices (rank r) are added to some
layers and only those are trained, so the GPU only has to keep gradients for about
1% of the weights. The result is a small "adapter" folder (tens of MB).

Usage (on Colab):
  pip install -q peft trl datasets
  pip uninstall -y torchao   # Colab ships torchao 0.10, which new peft refuses to load; peft works without it
  python train/finetune_lora.py --train /content/train.jsonl --out /content/adapter_msa \
         --model Qwen/Qwen2.5-Coder-1.5B-Instruct --epochs 1

Free Colab can disconnect at any time and /content is then wiped. So for long runs, put --out
on Google Drive (/content/drive/MyDrive/...): a checkpoint is saved every --save-steps updates,
and running the SAME command again continues from the last checkpoint instead of starting over.
"""
import argparse
import math
from pathlib import Path

import torch
import transformers
import trl
from datasets import load_dataset
from peft import LoraConfig
from transformers import AutoModelForCausalLM, AutoTokenizer
from trl import SFTConfig, SFTTrainer


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--train", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--model", default="Qwen/Qwen2.5-Coder-1.5B-Instruct")
    parser.add_argument("--epochs", type=float, default=1)
    parser.add_argument("--lr", type=float, default=2e-4)
    parser.add_argument("--rank", type=int, default=16)
    parser.add_argument("--save-steps", type=int, default=50, help="checkpoint every N updates")
    parser.add_argument("--max-length", type=int, default=2048, help="tokens; longer examples get cut")
    args = parser.parse_args()
    print("transformers", transformers.__version__, "| trl", trl.__version__)

    tokenizer = AutoTokenizer.from_pretrained(args.model)
    model = AutoModelForCausalLM.from_pretrained(args.model, dtype=torch.float16, device_map="auto")

    lora = LoraConfig(
        r=args.rank,              # size of the small matrices: bigger = more capacity, more memory
        lora_alpha=args.rank * 2, # scaling of the LoRA update (2 x r is a common choice)
        lora_dropout=0.05,
        target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],
        task_type="CAUSAL_LM",
    )

    data = load_dataset("json", data_files=args.train, split="train")
    # warm up the learning rate over the first ~3% of updates
    # (computed by hand: newer transformers versions removed warmup_ratio)
    updates = math.ceil(len(data) / 16 * args.epochs)
    warmup = max(1, int(updates * 0.03))

    config = SFTConfig(
        output_dir=args.out,
        num_train_epochs=args.epochs,
        per_device_train_batch_size=2,
        gradient_accumulation_steps=8,   # effective batch = 2 x 8 = 16 examples per update
        learning_rate=args.lr,
        lr_scheduler_type="cosine",
        warmup_steps=warmup,
        max_length=args.max_length,      # longer examples get cut (our schema prompt is ~1,700 tokens)
        fp16=True,                       # T4 has no bf16
        gradient_checkpointing=True,     # saves memory, costs some speed
        logging_steps=10,
        save_steps=args.save_steps,
        save_total_limit=2,
        report_to="none",
        seed=2026,
    )

    trainer = SFTTrainer(model=model, args=config, train_dataset=data,
                         processing_class=tokenizer, peft_config=lora)
    # resume if an earlier (disconnected) run left a checkpoint in --out
    resume = any(Path(args.out).glob("checkpoint-*"))
    print("resuming from last checkpoint" if resume else "starting from scratch")
    trainer.train(resume_from_checkpoint=resume or None)
    trainer.save_model(args.out)
    print("saved adapter to", args.out)


if __name__ == "__main__":
    main()
