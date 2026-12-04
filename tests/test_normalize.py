import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from normalize import normalize, to_western_digits


def test_alef_forms_become_plain_alef():
    assert normalize("أحمد إبراهيم آمال") == "احمد ابراهيم امال"


def test_alef_maqsura_only_at_word_end():
    assert normalize("مستوى على") == "مستوي علي"


def test_taa_marbuta_becomes_haa():
    assert normalize("الجيزة") == "الجيزه"


def test_diacritics_and_tatweel_removed():
    assert normalize("بيدرّس الـطلاب مُعَدَّل") == "بيدرس الطلاب معدل"


def test_arabic_indic_and_persian_digits():
    assert to_western_digits("ربيع ٢٠٢٦") == "ربيع 2026"
    assert to_western_digits("۱۲۳") == "123"


def test_digits_only_function_keeps_spelling():
    # the model sees this one, so letters must stay as they are
    assert to_western_digits("الجيزة ٣") == "الجيزة 3"


def test_extra_spaces_collapsed():
    assert normalize("  كام   طالب ") == "كام طالب"
