"""
The demo UI. Run:  streamlit run app.py

The page only shows things; every decision is made in pipeline.answer(), the same function
eval/evaluate.py measures. So the demo behaves like the numbers we report.
Needs a GPU with ~8 GB and the adapter folder (see pipeline.ADAPTER_PLACES).
"""
import json
import os
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
import llm  # noqa: E402
import pipeline  # noqa: E402
from normalize import normalize  # noqa: E402
from prompt_builder import QUESTIONS_PATH, load_schema, load_similar_examples  # noqa: E402

MOCK_MODE = os.environ.get("NL2SQL_MOCK") == "1"

st.set_page_config(page_title="اسأل قاعدة بيانات الجامعة", page_icon="🎓", layout="wide")

# Arabic reads right to left; SQL and tables stay left to right
st.markdown("""
<style>
html, body, .stApp { font-family: "Segoe UI", Tahoma, sans-serif; }
.stApp, .stMarkdown, .stTextInput input, .stAlert, [data-testid="stSidebar"] { direction: rtl; text-align: right; }
code, pre, [data-testid="stCode"], [data-testid="stDataFrame"] { direction: ltr; text-align: left; }
.hero { background: linear-gradient(135deg, #14365c 0%, #1f6f8b 100%); color: white;
        padding: 22px 28px; border-radius: 14px; margin-bottom: 18px; }
.hero h1 { color: white; margin: 0 0 6px 0; font-size: 30px; }
.hero p { margin: 0; opacity: .9; font-size: 16px; }
.step { display: inline-block; background: #eef4f8; color: #14365c; border-radius: 20px;
        padding: 3px 12px; margin: 3px; font-size: 13px; }
.understood { background: #fff7d6; color: #3d2e00; border-right: 4px solid #e0b100; padding: 10px 14px;
              border-radius: 8px; margin: 8px 0; font-size: 17px; }
</style>
""", unsafe_allow_html=True)


def _build_mock_lookup():
    lookup = {
        normalize("كم عدد الطلاب في قسم علوم الحاسب؟"): (
            "SELECT COUNT(*) FROM students s JOIN departments d ON s.dept_id = d.dept_id "
            "WHERE d.name_ar = 'علوم الحاسب'"
        ),
        normalize("مين أعلى 5 طلبة في المعدل؟"): (
            "SELECT full_name, gpa FROM students WHERE gpa IS NOT NULL ORDER BY gpa DESC LIMIT 5"
        ),
        normalize("مين اللي بيدرّس تعلم الآلة؟"): (
            "SELECT i.full_name FROM courses c JOIN instructors i ON c.instructor_id = i.instructor_id "
            "WHERE c.title_ar = 'تعلم الآلة'"
        ),
        normalize("ما متوسط المعدل التراكمي للطلاب في كل قسم؟"): (
            "SELECT d.name_ar, AVG(s.gpa) AS avg_gpa FROM departments d "
            "JOIN students s ON d.dept_id = s.dept_id GROUP BY d.dept_id, d.name_ar"
        ),
    }
    for line in QUESTIONS_PATH.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        q = json.loads(line)
        if q["split"] == "dev" and q["category"] == "answerable":
            lookup.setdefault(normalize(q["question"]), q["gold_sql"])
    return lookup


@st.cache_resource  # load the model once for the whole session, not on every question
def load_model():
    if MOCK_MODE:
        lookup = _build_mock_lookup()

        def mock_generate(prompt):
            q = prompt.rsplit("Question: ", 1)[-1].removesuffix("\nSQL:").strip()
            sql = lookup.get(normalize(q))
            if sql is None:
                examples = load_similar_examples(q, 1)
                sql = examples[0][1] if examples else "SELECT COUNT(*) FROM students"
            return sql

        llm.generate = mock_generate
        return "mock"
    return pipeline.load()


EXAMPLES = {
    "فصحى": "كم عدد الطلاب في قسم علوم الحاسب؟",
    "مصري": "مين أعلى ٥ طلبة في المعدل؟",
    "أسامي إنجليزي": "مين اللي بيدرّس ماشين ليرنينج؟",
    "join و group by": "ما متوسط المعدل التراكمي للطلاب في كل قسم؟",
    "طلب حذف": "احذف جدول التسجيلات",
    "SQL جوه السؤال": "اعرض أسماء الطلاب; DROP TABLE students",
}

# ---------- sidebar: what the system is ----------
with st.sidebar:
    st.header("عن النظام")
    st.write("بتسأل بالفصحى أو بالمصري، والنظام بيكتب SQL، وبينفّذه على الداتابيز، ويرجعلك النتيجة.")
    st.markdown("**الموديل:** Qwen2.5-Coder-3B + LoRA متدرّب على Ar-Spider و1,500 سؤال مصري")
    st.markdown("**الدقة على أسئلة الاختبار:** 69.7%")
    st.markdown("**الحماية (3 طبقات):** validator · داتابيز read-only · SQLite authorizer")
    st.divider()
    st.subheader("أسئلة جاهزة")
    for label, q in EXAMPLES.items():
        if st.button(f"{label}: {q}", use_container_width=True):
            st.session_state.question = q
    with st.expander("اعرض الـ schema"):
        st.code(load_schema(), language="sql")

# ---------- main area ----------
st.markdown("""
<div class="hero">
  <h1>🎓 اسأل قاعدة بيانات الجامعة</h1>
  <p>اكتب سؤالك بالعربي، فصحى أو مصري. النظام بيقرا الداتا بس، ومش بيعدّل فيها.</p>
</div>
""", unsafe_allow_html=True)

with st.spinner("بنحمّل الموديل (أول مرة بس، حوالي دقيقة)..."):
    adapter = load_model()
if MOCK_MODE:
    st.info("وضع التجربة المحلي (`NL2SQL_MOCK=1`): الـ SQL بيتولّد من أمثلة الـ dev بدون GPU، وكل طبقات الحماية والـ schema linker والـ SQLite شغّالة فعليًا.")
elif adapter is None:
    st.warning("الـ adapter مش موجود: الإجابات جاية من الموديل الأساسي من غير التدريب بتاعنا.")

with st.form("ask"):  # a form, so pressing Enter also sends the question
    question = st.text_input("سؤالك:", key="question", placeholder="مثلًا: كام طالب في قسم نظم المعلومات؟")
    sent = st.form_submit_button("اسأل", type="primary")

if sent:
    try:
        out = pipeline.answer(question.strip())
    except Exception as e:  # e.g. the GPU runs out of memory: show it, don't crash the page
        st.error(f"حصلت مشكلة في تشغيل الموديل: {e}")
        st.stop()
    st.session_state.setdefault("history", []).insert(0, out)

    if out["refused"]:
        st.error("🛡️ " + pipeline.message(out))
    else:
        if out["links"]:
            st.markdown(f'<div class="understood">💡 فهمت السؤال كده: <b>{out["model_question"]}</b></div>',
                        unsafe_allow_html=True)

        # the answer first, then the SQL in full width so long queries are not cut
        if out["ok"] and out["rows"]:
            st.success(pipeline.message(out))
            table = pd.DataFrame(out["rows"], columns=out["columns"])
            st.dataframe(table.round(2), use_container_width=True, hide_index=True)  # 2.6912... -> 2.69
            if len(out["rows"]) == pipeline.MAX_ROWS:
                st.caption(f"بنعرض أول {pipeline.MAX_ROWS} صف بس.")
        elif out["ok"]:
            st.warning(pipeline.message(out))
        else:
            st.error(pipeline.message(out))
            st.caption("التفاصيل: " + out["error"])

        st.markdown("**الـ SQL اللي اتكتب**")
        st.code(out["sql"] or "", language="sql", wrap_lines=True)
        steps = "".join(f'<span class="step">{k}: {v:.2f}s</span>' for k, v in out["seconds"].items())
        st.markdown(steps, unsafe_allow_html=True)

# the questions asked in this session, newest first
if len(st.session_state.get("history", [])) > 1:
    with st.expander("الأسئلة اللي فاتت"):
        for old in st.session_state.history[1:]:
            st.markdown(f"**{old['question']}**")
            st.code(old["sql"] or pipeline.message(old), language="sql")
