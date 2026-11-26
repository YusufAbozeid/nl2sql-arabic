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
repo = f"https://{token}@github.com/YusufAbozeid/nl2sql-arabic.git"
run = lambda *cmd: subprocess.run(cmd, check=True, cwd="/tmp/nl2sql-arabic" if cmd[0] != "git" or cmd[1] != "clone" else "/tmp")

run("git", "clone", "-q", "-b", "feature/finetune", repo, "/tmp/nl2sql-arabic")
run("git", "fetch", "-q", "origin", "data/egyptian")
run("git", "checkout", "origin/data/egyptian", "--", "data/egyptian/sources.jsonl")
run("git", "remote", "set-url", "origin", "https://github.com/YusufAbozeid/nl2sql-arabic.git")  # drop the token from .git/config
del token, repo

!bash /tmp/nl2sql-arabic/train/kaggle_run.sh
```

Then **Save Version -> Save & Run All (Commit) -> Save**. You can close the browser.
The run takes about 4 hours (2.5 h training + evaluation).

## Results
Open the notebook -> **Output** tab:
- `results/summary.txt`: the RESULT lines (EX on our dev and on all 1,034 Ar-Spider questions, base vs adapter)
- `results/*.jsonl`: every prediction, for error analysis
- `adapter_full_3b/`: the trained LoRA adapter
