import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from schema_linker import load_glossary, link
import sqlite3

DB = Path(__file__).resolve().parent.parent / "data" / "university.db"


def test_egyptian_transliteration():
    assert link("مين اللي بيدرّس ماشين ليرنينج؟")[0] == "مين اللي بيدرّس تعلم الآلة؟"


def test_al_prefix_is_replaced_by_the_real_name():
    assert link("كام واحد جاب A في الديب ليرنينج؟")[0] == "كام واحد جاب A في التعلم العميق؟"


def test_glued_preposition_is_kept():
    assert link("مهتم بالديب ليرنينج")[0] == "مهتم بالتعلم العميق"


def test_english_and_al_with_tatweel():
    assert link("مين خد الـ NLP؟")[0] == "مين خد معالجة اللغات الطبيعية؟"


def test_longest_term_wins():
    assert link("ادفانسد داتابيز")[0] == "قواعد البيانات المتقدمة"
    assert link("كالكولاس 2")[0] == "التفاضل والتكامل 2"


def test_short_abbreviation_needs_capitals():
    assert link("قسم IS")[0] == "قسم نظم المعلومات"
    assert link("this is fine")[0] == "this is fine"


def test_whole_words_only():
    # "ماث" must not change inside another word
    assert link("ماثيو")[0] == "ماثيو"


def test_no_change_returns_empty_list():
    assert link("كام طالب في الجامعة؟") == ("كام طالب في الجامعة؟", [])


def test_every_glossary_name_exists_in_the_database():
    conn = sqlite3.connect(f"file:{DB.as_posix()}?mode=ro", uri=True)
    real = {r[0] for r in conn.execute("SELECT name_ar FROM departments UNION SELECT title_ar FROM courses")}
    conn.close()
    # "التفاضل والتكامل" alone is on purpose: it keeps the question ambiguous (1 or 2?)
    names = {name for _, name in load_glossary()} - {"التفاضل والتكامل"}
    assert names <= real, names - real
