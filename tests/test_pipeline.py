import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import llm
import pipeline

# these tests don't load the model: we replace llm.generate with a fake one
# and check that the other steps (prompt, repair, executor) are wired correctly


def test_answer_runs_the_sql(monkeypatch):
    seen = {}

    def fake_generate(prompt):
        seen["prompt"] = prompt
        return "```sql\nSELECT COUNT(*) FROM students;\n```"

    monkeypatch.setattr(llm, "generate", fake_generate)
    out = pipeline.answer("كام طالب في الجامعة؟")

    assert out["sql"] == "SELECT COUNT(*) FROM students"
    assert out["ok"] is True
    assert out["rows"][0][0] > 0
    # the prompt has the schema, 3 examples and the question at the end
    assert "Database schema:" in seen["prompt"]
    assert seen["prompt"].count("Question: ") == 4
    assert seen["prompt"].endswith("Question: كام طالب في الجامعة؟\nSQL:")


def test_bad_sql_returns_error_not_crash(monkeypatch):
    monkeypatch.setattr(llm, "generate", lambda prompt: "SELECT name FROM no_table")
    out = pipeline.answer("سؤال")
    assert out["ok"] is False
    assert "no_table" in out["error"]


def test_write_queries_are_blocked(monkeypatch):
    monkeypatch.setattr(llm, "generate", lambda prompt: "DELETE FROM students")
    out = pipeline.answer("امسح الطلاب")
    assert out["ok"] is False


def test_adapter_found_from_env(monkeypatch, tmp_path):
    (tmp_path / "adapter_config.json").write_text("{}")
    monkeypatch.setattr(pipeline, "ADAPTER_PLACES", [str(tmp_path)])
    assert pipeline.find_adapter() == str(tmp_path)


def test_no_adapter_found(monkeypatch, tmp_path):
    monkeypatch.setattr(pipeline, "ADAPTER_PLACES", [None, str(tmp_path / "missing")])
    assert pipeline.find_adapter() is None
