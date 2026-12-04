"""
The demo UI (part 🅳). Run:  streamlit run app.py

It calls the same pipeline.answer() that eval/evaluate.py measures, and shows every step:
the question the model saw (after the schema linker), the SQL, the rows, and the time.
Needs a GPU with ~8 GB and the adapter folder (see pipeline.ADAPTER_PLACES).
"""
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
import pipeline  # noqa: E402
from prompt_builder import load_schema  # noqa: E402

st.set_page_config(page_title="اسأل قاعدة بيانات الجامعة", page_icon="🎓")
# Arabic is written right to left; the SQL stays left to right
st.markdown("""<style>
.stApp, .stTextInput input, .stMarkdown { direction: rtl; text-align: right; }
code, pre, .stCode { direction: ltr; text-align: left; }
</style>""", unsafe_allow_html=True)


@st.cache_resource  # load the model once, not on every question
def load_model():
    return pipeline.load()


st.title("🎓 اسأل قاعدة بيانات الجامعة")
st.caption("اكتب سؤالك بالفصحى أو بالمصري. النظام بيقرا الداتا بس، ومش بيعدّل فيها.")

with st.spinner("بنحمّل الموديل (أول مرة بس)..."):
    adapter = load_model()
if adapter is None:
    st.warning("الـ adapter مش موجود: الإجابات جاية من الموديل الأساسي من غير التدريب بتاعنا.")

examples = ["كام طالب في قسم علوم الحاسب؟", "مين اللي بيدرّس ماشين ليرنينج؟", "ما متوسط المعدل التراكمي لكل قسم؟"]
choice = st.selectbox("أو جرّب سؤال جاهز:", [""] + examples)
question = st.text_input("سؤالك:", value=choice)

if st.button("اسأل", type="primary"):
    try:
        out = pipeline.answer(question.strip())
    except Exception as e:  # e.g. the GPU runs out of memory: show it, don't crash the page
        st.error(f"حصلت مشكلة في تشغيل الموديل: {e}")
        st.stop()

    if out["refused"]:
        st.error(pipeline.message(out))
    else:
        if out["links"]:
            st.info("فهمت السؤال كده: " + out["model_question"])
        st.subheader("الـ SQL")
        st.code(out["sql"] or "", language="sql")

        if out["ok"] and out["rows"]:
            st.success(pipeline.message(out))
            st.dataframe(pd.DataFrame(out["rows"], columns=out["columns"]), use_container_width=True)
            if len(out["rows"]) == pipeline.MAX_ROWS:
                st.caption(f"بنعرض أول {pipeline.MAX_ROWS} صف بس.")
        elif out["ok"]:
            st.warning(pipeline.message(out))
        else:
            st.error(pipeline.message(out))
            st.caption("التفاصيل: " + out["error"])

        times = "  ·  ".join(f"{k}: {v:.2f}s" for k, v in out["seconds"].items())
        st.caption("الوقت: " + times)

with st.expander("اعرض الـ schema"):
    st.code(load_schema(), language="sql")
