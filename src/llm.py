MODEL_NAME = "Qwen/Qwen2.5-Coder-3B-Instruct"
SYSTEM_PROMPT = "You are an expert SQLite assistant. Return only one SQL query, nothing else."

# loaded once, then reused (loading takes ~1 minute)
model = None
tokenizer = None


def load_model(model_name=MODEL_NAME):
    global model, tokenizer
    # imported here, not at the top, so extract_sql can be tested on a laptop without torch
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(model_name)
    model = AutoModelForCausalLM.from_pretrained(model_name, dtype=torch.float16, device_map="auto")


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
