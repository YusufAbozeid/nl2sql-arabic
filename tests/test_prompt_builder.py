import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from prompt_builder import build_prompt, load_examples, load_value_hints


def test_prompt_has_schema_hints_and_question():
    prompt = build_prompt("كام طالب في الجامعة؟")
    assert "CREATE TABLE students" in prompt
    assert "الذكاء الاصطناعي" in prompt  # real department name from the DB
    assert prompt.endswith("Question: كام طالب في الجامعة؟\nSQL:")


def test_hints_have_real_names():
    hints = load_value_hints()
    assert "الذكاء الاصطناعي" in hints
    assert "قواعد البيانات" in hints


def test_examples_come_from_dev_only():
    import json
    root = Path(__file__).resolve().parent.parent
    test_questions = set()
    for line in open(root / "data" / "questions.jsonl", encoding="utf-8"):
        q = json.loads(line)
        if q["split"] == "test":
            test_questions.add(q["question"])

    examples = load_examples(10)
    assert len(examples) == 10
    for question, sql in examples:
        assert question not in test_questions


def test_exclude_group():
    first = load_examples(1)[0]
    # g001 is the first dev group, so excluding it must give a different example
    other = load_examples(1, exclude_group="g001")[0]
    assert first != other


def test_similarity_basic():
    from prompt_builder import similarity
    assert similarity("كام طالب في القاهرة", "كام طالب في القاهرة") == 1.0
    assert similarity("كام طالب", "مين الدكتور") == 0.0
    # "الطلاب" vs "طلاب": normalize drops "ال", so they count as the same word
    assert similarity("عدد الطلاب", "عدد طلاب") == 1.0


def test_similar_examples_are_related_and_skip_own_group():
    from prompt_builder import load_similar_examples
    # q060 is "كم عدد طلاب قسم علوم الحاسب؟" in group g031
    examples = load_similar_examples("كم عدد طلاب قسم علوم الحاسب؟", 3, exclude_group="g031")
    assert len(examples) == 3
    for question, sql in examples:
        assert "علوم الحاسب" not in question  # its own group is excluded
    # the closest examples should be about students / departments, not something random
    assert any("قسم" in q or "طلاب" in q for q, _ in examples)


def test_similar_examples_are_dev_only():
    import json
    from prompt_builder import load_similar_examples
    root = Path(__file__).resolve().parent.parent
    test_q = {json.loads(l)["question"] for l in open(root / "data" / "questions.jsonl", encoding="utf-8")
              if json.loads(l)["split"] == "test"}
    for q, _ in load_similar_examples("كام طالب ساقط في مادة البرمجة؟", 5):
        assert q not in test_q


def test_examples_go_into_prompt():
    examples = [("كام دكتور؟", "SELECT COUNT(*) FROM instructors")]
    prompt = build_prompt("كام طالب؟", examples=examples)
    assert "Question: كام دكتور؟\nSQL: SELECT COUNT(*) FROM instructors" in prompt
