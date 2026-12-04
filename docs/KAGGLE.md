# Running the full experiment on Kaggle

Why Kaggle: free Colab disconnected our 2.5 h training run overnight, and then refused a GPU
(usage limit). Kaggle gives about 30 free GPU hours a week, and **Save Version -> Save & Run All**
runs the notebook in the background for up to 12 h, even with the laptop closed. Everything in
`/kaggle/working` is kept as the run's output.

## One-time setup (each person does this with their own account)
1. Create a Kaggle account and **verify your phone number** (Settings -> Phone verification). Without it there is no GPU or internet.
2. New notebook -> right panel -> **Session options**:
   - Accelerator: **GPU T4 x2** (we use one)
   - Internet: **On**
3. **Add-ons -> Secrets -> Add secret**. Label: `GH_TOKEN`, value: a GitHub token with read access to the repo. Turn on "attached" for this notebook.
   The token never goes in the code or in chat.

## The notebook (one cell)
```python
import subprocess
from kaggle_secrets import UserSecretsClient

token = UserSecretsClient().get_secret("GH_TOKEN")
url = "github.com/YusufAbozeid/nl2sql-arabic.git"
subprocess.run(["git", "clone", "-q", "-b", "feature/finetune", f"https://{token}@{url}", "/tmp/nl2sql-arabic"], check=True)
for cmd in (["git", "fetch", "-q", "origin", "data/egyptian"],
            ["git", "checkout", "origin/data/egyptian", "--", "data/egyptian/sources.jsonl"],
            ["git", "remote", "set-url", "origin", f"https://{url}"]):  # last one removes the token from .git/config
    subprocess.run(cmd, check=True, cwd="/tmp/nl2sql-arabic")
del token

!bash /tmp/nl2sql-arabic/train/kaggle_run.sh
```

Then **Save Version -> Save & Run All (Commit) -> Save**. You can close the browser.
The run takes about 4 hours (2.5 h training + evaluation).

## Results
Open the notebook -> **Output** tab:
- `results/summary.txt`: the RESULT lines (EX on our dev and on all 1,034 Ar-Spider questions, base vs adapter)
- `results/*.jsonl`: every prediction, for error analysis
- `adapter_full_3b/`: the trained LoRA adapter

These outputs are saved as the private dataset `yusufabozeid/nl2sql-arabic-adapter-f3`.

## Asking the trained model a question (no training needed)
This is an interactive notebook, not Save & Run All. Use the same session options and secret as above, then:
1. Right panel -> **Add Input** -> **Your Work** -> `nl2sql-arabic-adapter-f3`.
   `src/pipeline.py` finds it by itself at `/kaggle/input/datasets/yusufabozeid/nl2sql-arabic-adapter-f3/adapter_full_3b`.
2. Run:
```python
import subprocess
from kaggle_secrets import UserSecretsClient

token = UserSecretsClient().get_secret("GH_TOKEN")
url = "github.com/YusufAbozeid/nl2sql-arabic.git"
subprocess.run(["git", "clone", "-q", "-b", "feature/pipeline", f"https://{token}@{url}", "/tmp/nl2sql-arabic"], check=True)
subprocess.run(["git", "remote", "set-url", "origin", f"https://{url}"], check=True, cwd="/tmp/nl2sql-arabic")
del token
!pip install -q "transformers==5.22.1" "peft==0.21.2" sqlglot && pip uninstall -y -q torchao
```
```python
import sys
sys.path.insert(0, "/tmp/nl2sql-arabic/src")
import pipeline
pipeline.load()        # about 1 minute, once
pipeline.answer("كام طالب في قسم علوم الحاسب؟")
```

## The live demo and the final evaluation
Both notebooks are in `notebooks/`. In Kaggle: **File -> Import Notebook**, then use the same session
options, secret and input as above.

- `notebooks/demo_kaggle.ipynb` is the live demo. Run the first two cells about 15 minutes before
  the discussion (model loading takes ~3 minutes). Each demo cell then answers in a few seconds:
  MSA, Egyptian, English course names, a join, two refused requests, and information we don't have.
- `notebooks/eval_kaggle.ipynb` gives the final numbers (Save & Run All). It runs `eval/evaluate.py` on dev
  with and without the schema linker, keeps the setting that is better **on dev**, and only then runs
  the test split once with `--final`. The numbers are in `summary.txt` in the Output tab.
