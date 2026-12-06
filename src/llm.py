MODEL_NAME = "Qwen/Qwen2.5-Coder-3B-Instruct"
SYSTEM_PROMPT = "You are an expert SQLite assistant. Return only one SQL query, nothing else."

# loaded once, then reused (loading takes ~1 minute)
model = None
tokenizer = None
loaded = None  # (model_name, adapter) of the model in memory
# the 3B model in float16 needs ~6.2 GB for its weights, plus room to generate
NEEDED_GPU_BYTES = 6.5e9


class NotEnoughGPUMemory(RuntimeError):
    pass


def load_model(model_name=MODEL_NAME, adapter=None):
    # adapter: folder saved by train/finetune_lora.py (our fine-tuned LoRA weights), or None
    global model, tokenizer, loaded
    if loaded == (model_name, adapter):
        # already in memory. Streamlit can call this again (e.g. after app.py changes);
        # a second copy would not fit in an 8 GB GPU
        return
    # imported here, not at the top, so extract_sql can be tested on a laptop without torch
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    if torch.cuda.is_available():
        free, _ = torch.cuda.mem_get_info()
        if free < NEEDED_GPU_BYTES:
            # usually a second copy of the app is already running and holds the GPU.
            # Loading anyway would put part of the model on the CPU: very slow, and the
            # LoRA weights are not applied to those parts, so the answers would be wrong.
            raise NotEnoughGPUMemory(f"only {free / 1e9:.1f} GB free on the GPU, need {NEEDED_GPU_BYTES / 1e9:.1f} GB")
    tokenizer = AutoTokenizer.from_pretrained(model_name)
    model = AutoModelForCausalLM.from_pretrained(model_name, dtype=torch.float16, device_map="auto")
    if adapter:
        from peft import PeftModel
        model = PeftModel.from_pretrained(model, adapter)
        model = model.merge_and_unload()  # fold the LoRA weights in, so generation is as fast as before
    loaded = (model_name, adapter)


def generate(prompt):
    if model is None:
        load_model()

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": prompt},
    ]
    text = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    inputs = tokenizer(text, return_tensors="pt").to(model.device)
    # do_sample=False -> same question always gives the same answer
    output = model.generate(**inputs, max_new_tokens=300, do_sample=False)
    new_tokens = output[0][inputs["input_ids"].shape[1]:]
    return tokenizer.decode(new_tokens, skip_special_tokens=True)


def extract_sql(text):
    # the model sometimes wraps the query in ```sql ... ``` or keeps writing
    # "Question: ... SQL: ..." after it. we keep only the first query.
    text = text.strip()

    if "```" in text:
        text = text.split("```")[1]
        if text.lower().startswith("sql"):
            text = text[3:]

    if text.startswith("SQL:"):
        text = text[4:]

    lines = []
    for line in text.strip().splitlines():
        if line.strip() == "" or line.startswith("Question:") or line.startswith("SQL:"):
            break
        lines.append(line)
    sql = "\n".join(lines)

    return sql.split(";")[0].strip()
