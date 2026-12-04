"""
Arabic text normalization (part 🅲).

Two functions, on purpose:
  to_western_digits(text): only turns ٠-٩ into 0-9. This is what the model sees,
      because the model was trained on questions with their normal spelling.
      Changing ة to ه in its input would show it text it never saw in training.
  normalize(text): the full normalization, used only for MATCHING
      (glossary lookups, finding similar examples, value repair). There we want
      "الجيزة" / "الجيزه" / "الجِيزة" to give the same key.
"""
import re

# ٠١٢٣٤٥٦٧٨٩ (Arabic-Indic) and ۰۱۲۳۴۵۶۷۸۹ (Persian, some keyboards type these)
DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")

# ً ٌ ٍ َ ُ ِ ّ ْ are U+064B..U+0652; the superscript alef ٰ is U+0670; tatweel ـ is U+0640
DIACRITICS = re.compile("[ً-ْٰـ]")


def to_western_digits(text):
    return text.translate(DIGITS)


def normalize(text):
    text = to_western_digits(text)
    text = DIACRITICS.sub("", text)
    text = re.sub("[أإآ]", "ا", text)
    text = re.sub(r"ى\b", "ي", text)  # ى only at the end of a word, where people mix it with ي
    text = text.replace("ة", "ه")
    return " ".join(text.split())  # also collapse repeated spaces
