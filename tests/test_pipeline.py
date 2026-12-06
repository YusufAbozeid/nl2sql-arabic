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

    assert out["sql"] == "SELECT COUNT(*) FROM students LIMIT 100"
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
    # the question looks harmless, but the model writes a DELETE: the validator stops it
    monkeypatch.setattr(llm, "generate", lambda prompt: "DELETE FROM students")
    out = pipeline.answer("كام طالب؟")
    assert out["ok"] is False
    assert "validator" in out["error"]


def test_write_request_is_refused_before_the_model(monkeypatch):
    def must_not_run(prompt):
        raise AssertionError("the model should not be called")

    monkeypatch.setattr(llm, "generate", must_not_run)
    out = pipeline.answer("امسح الطلاب")
    assert out["ok"] is False and out["refused"] is True


def test_linker_rewrites_the_question_the_model_sees(monkeypatch):
    seen = {}

    def fake_generate(prompt):
        seen["prompt"] = prompt
        return "SELECT COUNT(*) FROM courses"

    monkeypatch.setattr(llm, "generate", fake_generate)
    out = pipeline.answer("مين بيدرّس ماشين ليرنينج في ترم ٢٠٢٥؟")
    assert out["model_question"] == "مين بيدرّس تعلم الآلة في ترم 2025؟"
    assert out["links"] == [("ماشين ليرنينج", "تعلم الآلة")]
    assert seen["prompt"].endswith("Question: مين بيدرّس تعلم الآلة في ترم 2025؟\nSQL:")


def test_limit_added_for_users_not_for_evaluation(monkeypatch):
    monkeypatch.setattr(llm, "generate", lambda prompt: "SELECT full_name FROM students")
    assert len(pipeline.answer("كل الطلبة")["rows"]) == 100
    assert len(pipeline.answer("كل الطلبة", max_rows=None)["rows"]) == 500


def test_adapter_found_from_env(monkeypatch, tmp_path):
    (tmp_path / "adapter_config.json").write_text("{}")
    monkeypatch.setattr(pipeline, "ADAPTER_PLACES", [str(tmp_path)])
    assert pipeline.find_adapter() == str(tmp_path)


def test_no_adapter_found(monkeypatch, tmp_path):
    monkeypatch.setattr(pipeline, "ADAPTER_PLACES", [None, str(tmp_path / "missing")])
    assert pipeline.find_adapter() is None


def test_messages_for_every_case(monkeypatch):
    assert "اكتب" in pipeline.message(pipeline.answer(""))
    assert "بيقرا الداتا بس" in pipeline.message(pipeline.answer("احذف جدول التسجيلات"))
    monkeypatch.setattr(llm, "generate", lambda prompt: "SELECT scholarship FROM students")
    assert "مش قادر أجاوب" in pipeline.message(pipeline.answer("مين واخد منحة؟"))
    monkeypatch.setattr(llm, "generate", lambda prompt: "SELECT full_name FROM students WHERE gpa > 5")
    assert "مفيش ولا نتيجة" in pipeline.message(pipeline.answer("مين معدله فوق 5؟"))
    monkeypatch.setattr(llm, "generate", lambda prompt: "SELECT COUNT(*) FROM students")
    assert "نتيجة واحدة" in pipeline.message(pipeline.answer("كام طالب؟"))
    monkeypatch.setattr(llm, "generate", lambda prompt: "SELECT full_name FROM students LIMIT 5")
    assert pipeline.message(pipeline.answer("أي 5 طلبة")) == "لقيت 5 نتايج."


def test_model_is_not_loaded_twice(monkeypatch):
    # if the same model is already in memory, load_model returns before importing torch
    monkeypatch.setattr(llm, "loaded", (llm.MODEL_NAME, "some/adapter"))
    llm.load_model(adapter="some/adapter")  # would take a minute (or fail without a GPU) if it loaded


def test_refuses_to_load_when_the_gpu_is_full(monkeypatch):
    # a second copy of the app holds the GPU: loading must stop with a clear error,
    # not spill the model onto the CPU (slow, and the LoRA weights would not apply)
    import pytest
    torch = pytest.importorskip("torch")
    monkeypatch.setattr(llm, "loaded", None)
    monkeypatch.setattr(torch.cuda, "is_available", lambda: True)
    monkeypatch.setattr(torch.cuda, "mem_get_info", lambda: (1e9, 8e9))
    with pytest.raises(llm.NotEnoughGPUMemory):
        llm.load_model(adapter="some/adapter")
