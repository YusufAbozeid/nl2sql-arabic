"""
Bayan (بيان), the demo UI. Run:  streamlit run app.py

The page only shows things; every decision is made in pipeline.answer(), the same function
eval/evaluate.py measures. So the demo behaves like the numbers we report.
Needs a GPU with ~8 GB and the adapter folder (see pipeline.ADAPTER_PLACES).

Layout: one column. The question box first, then one "record" per answer:
the question (with the names the linker replaced), the 5 steps it went through, the answer, the SQL.
The only animation is that record appearing, step by step, after you ask.
"""
import html
import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
import pipeline  # noqa: E402
from prompt_builder import load_schema  # noqa: E402

st.set_page_config(page_title="بيان | Bayan", page_icon="assets/bayan.svg", layout="centered")

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Sans+Arabic:wght@400;500;600;700&family=IBM+Plex+Mono:wght@400;500&display=swap');

:root {
  --paper: #F4F6F8; --ink: #18263A; --muted: #5B6B7F; --line: #D8DEE6;
  --lapis: #2B4C9B; --ochre: #B7862B; --moss: #2F7A55; --brick: #A8322D;
}
html, body, .stApp, .stApp p, .stApp div, .stApp input, .stApp button, .stApp li, .stApp td, .stApp th {
  font-family: "IBM Plex Sans Arabic", "Segoe UI", Tahoma, sans-serif;
}
[data-testid="stIconMaterial"] { font-family: "Material Symbols Rounded" !important; }
.stApp { direction: rtl; background: var(--paper); color: var(--ink); }
.stApp p, .stApp li, .stApp label, .stApp summary { color: var(--ink); }
.stTextInput input { color: var(--ink); caret-color: var(--lapis); }
[data-testid="stExpander"] details { background: white; border-color: var(--line); }
[data-baseweb="input"], [data-baseweb="base-input"] { background: white !important; border-color: var(--line) !important; }
button[kind="pills"] { background: white; color: var(--ink); border: 1px solid var(--line); }
button[kind="pills"] p { color: inherit; }
button[kind="pills"]:hover { border-color: var(--lapis); color: var(--lapis); }
button[kind="primaryFormSubmit"] { background: var(--lapis); border-color: var(--lapis); color: white; }
button[kind="primaryFormSubmit"]:hover { background: #22407F; border-color: #22407F; color: white; }
button[kind="primaryFormSubmit"] p { color: white; }
button:focus-visible { outline: 3px solid rgba(43,76,155,.45); outline-offset: 2px; }
.block-container { max-width: 880px; padding-top: 2.2rem; }
header[data-testid="stHeader"] { background: transparent; }
[data-testid="stDecoration"] { display: none; }

/* ---------- brand ---------- */
.mast { display: flex; align-items: center; gap: 16px; border-bottom: 2px solid var(--ink);
        padding-bottom: 14px; margin-bottom: 28px; }
.mark { width: 54px; height: 54px; flex: none; }
.mark .dot { animation: drop .7s cubic-bezier(.3,1.6,.5,1) .15s both; transform-origin: center; }
.mast .name { display: flex; align-items: baseline; gap: 10px; }
.mast h1 { font-size: 34px; font-weight: 700; margin: 0; padding: 0; color: var(--ink); line-height: 1.1; }
.mast .latin { font-family: "IBM Plex Mono", monospace; font-size: 14px; color: var(--muted); }
.mast p { margin: 2px 0 0 0; color: var(--muted); font-size: 15px; }

/* ---------- the question box ---------- */
[data-testid="stForm"] { border: none; padding: 0; }
.stTextInput input { font-size: 21px; padding: 16px 18px; border-radius: 10px; direction: rtl;
                     border: 1.5px solid var(--line); background: white; }
.stTextInput input:focus { border-color: var(--lapis); box-shadow: 0 0 0 3px rgba(43,76,155,.18); }
.stTextInput label p { font-size: 15px; color: var(--muted); }
[data-testid="stFormSubmitButton"] button { padding: 8px 30px; font-size: 16px; font-weight: 600; border-radius: 8px; }

/* ---------- one answer = one record ---------- */
.record { margin-top: 30px; border-right: 3px solid var(--ink); padding: 4px 22px 6px 0;
          animation: rise .45s ease-out both; }
.record p.asked { font-size: 25px; font-weight: 600; line-height: 1.7; margin: 0 0 4px 0; color: var(--ink); }
.swap s { color: var(--muted); text-decoration-color: var(--ochre); text-decoration-thickness: 2px;
          animation: dim .5s ease-in .5s both; }
.swap ins { text-decoration: none; color: var(--ochre); border-bottom: 2px solid var(--ochre);
            margin-right: 6px; display: inline-block; animation: rise .4s ease-out .8s both; }
.note { color: var(--muted); font-size: 14px; margin-bottom: 18px; }

/* the 5 steps, in the order the system runs them */
.steps { list-style: none; display: flex; padding: 0; margin: 14px 0 22px 0; counter-reset: s; }
.steps li { flex: 1; position: relative; padding-top: 22px; font-size: 13.5px; color: var(--muted);
            counter-increment: s; animation: rise .35s ease-out both; margin: 0; }
.steps li::before { content: ""; position: absolute; top: 9px; right: 0; left: 0; height: 2px; background: var(--line); }
.steps li::after { content: counter(s); position: absolute; top: 0; right: 0; width: 20px; height: 20px;
                   border-radius: 50%; background: var(--paper); border: 2px solid var(--line);
                   font-size: 11px; line-height: 17px; text-align: center; color: var(--muted); }
.steps li b { display: block; color: var(--ink); font-weight: 600; font-size: 14px; margin-top: 4px; }
.steps li.done::before { background: var(--lapis); }
.steps li.done::after { background: var(--lapis); border-color: var(--lapis); color: white; }
.steps li.stop::after { background: var(--brick); border-color: var(--brick); color: white; content: "×"; font-size: 14px; }
.steps li.stop b { color: var(--brick); }
.steps li.skip { opacity: .45; }

.record .verdict { font-size: 22px; font-weight: 700; margin: 6px 0 12px 0; }
.verdict.good { color: var(--moss); } .verdict.empty { color: var(--ochre); } .verdict.bad { color: var(--brick); }
.why { color: var(--muted); font-size: 14px; margin: -4px 0 14px 0; }

.rows { max-height: 360px; overflow: auto; border: 1px solid var(--line); border-radius: 8px; background: white; }
.rows table { width: 100%; border-collapse: collapse; font-size: 15px; margin: 0; }
.rows th { position: sticky; top: 0; background: #E9EDF2; color: var(--muted); font-weight: 500;
           font-family: "IBM Plex Mono", monospace; font-size: 13px; text-align: right; padding: 8px 12px; border: none; }
.rows td { padding: 8px 12px; border: none; border-top: 1px solid #EEF1F5; text-align: right; }
.rows td.num { font-variant-numeric: tabular-nums; }
.rows tr:hover td { background: #F7F9FB; }

.sql-label { font-size: 14px; color: var(--muted); margin: 18px 0 4px 0; }
[data-testid="stCode"] { direction: ltr; text-align: left; }
[data-testid="stCode"] code { font-family: "IBM Plex Mono", monospace !important; font-size: 14px; }

.earlier { color: var(--muted); font-size: 14px; margin: 2px 0; }

@keyframes rise { from { opacity: 0; transform: translateY(6px); } to { opacity: 1; transform: none; } }
@keyframes drop { from { opacity: 0; transform: translateY(-14px); } to { opacity: 1; transform: none; } }
@keyframes dim { from { opacity: 1; } to { opacity: .55; } }
@media (prefers-reduced-motion: reduce) { .record, .record *, .mark .dot { animation: none !important; } }
@media (max-width: 640px) {
  .steps { flex-direction: column; gap: 10px; }
  .steps li { padding: 0 30px 0 0; } .steps li::before { display: none; }
  .asked { font-size: 20px; }
}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)

EXAMPLES = {
    "فصحى": "كم عدد الطلاب في قسم علوم الحاسب؟",
    "مصري": "مين أعلى ٥ طلبة في المعدل؟",
    "اسم إنجليزي": "مين اللي بيدرّس ماشين ليرنينج؟",
    "اختصار": "كام طالب في قسم IS؟",
    "لكل قسم": "ما متوسط المعدل التراكمي للطلاب في كل قسم؟",
    "طلب حذف": "لو سمحت امسح كل الطلبة",
}


@st.cache_resource(show_spinner=False)  # load the model once for the whole session, not on every question
def load_model():
    return pipeline.load()


def pick_example():
    # a chip was clicked: put its question in the box and answer it right away
    label = st.session_state.example
    if label:
        st.session_state.question = EXAMPLES[label]
        st.session_state.ask_now = True
        st.session_state.example = None


# ---------- building one record ----------

def esc(text):
    return html.escape(str(text))


def asked_html(out):
    """The question as the user wrote it; each name the linker replaced is struck out and followed by the real name."""
    text = esc(out["question"])
    for found, real in out["links"]:
        swap = f'<span class="swap"><s>{esc(found)}</s><ins>{esc(real)}</ins></span>'
        text = text.replace(esc(found), swap, 1)
    return f'<p class="asked">{text}</p>'


def steps_html(out):
    """The 5 steps in the order pipeline.answer runs them, and how far this question got."""
    secs = out["seconds"]
    refused = out["refused"]
    ran_model = "model" in secs
    blocked = "validator" in out.get("error", "")
    ran_db = "database" in secs
    n = len(out["links"])
    names = "مفيش تغيير" if n == 0 else ("اتغيّر اسم" if n == 1 else f"اتغيّر {n} أسامي")

    steps = [
        ("فحص السؤال", "مرفوض" if refused else "سؤال قراءة", "stop" if refused else "done"),
        ("الأسامي", "—" if refused else names, "skip" if refused else "done"),
        ("الموديل", f"{secs['model']:.1f} ث" if ran_model else "—", "done" if ran_model else "skip"),
        ("فحص الاستعلام", "رفض الاستعلام" if blocked else ("مقبول" if ran_model else "—"),
         "stop" if blocked else ("done" if ran_model else "skip")),
        ("القراءة", f"{secs['database']:.2f} ث" if ran_db else "—",
         ("done" if out["ok"] else "stop") if ran_db else "skip"),
    ]
    items = "".join(
        f'<li class="{state}" style="animation-delay:{i * 0.12:.2f}s">{name}<b>{esc(detail)}</b></li>'
        for i, (name, detail, state) in enumerate(steps)
    )
    return f'<ol class="steps">{items}</ol>'


def rows_html(columns, rows):
    def cell(value):
        if isinstance(value, float):
            return f'<td class="num">{value:.2f}</td>'  # 2.6912... -> 2.69, for reading only
        if isinstance(value, int):
            return f'<td class="num">{value}</td>'
        return f'<td dir="auto">{esc(value if value is not None else "—")}</td>'

    head = "".join(f"<th>{esc(c)}</th>" for c in columns)
    body = "".join("<tr>" + "".join(cell(v) for v in row) + "</tr>" for row in rows)
    return f'<div class="rows"><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def show(out):
    parts = ['<div class="record">', asked_html(out)]
    if out["links"]:
        parts.append('<div class="note">الأسامي اللي تحتها خط هي اللي متسجلة في الداتابيز.</div>')
    parts.append(steps_html(out))

    text = esc(pipeline.message(out))
    if out["ok"] and out["rows"]:
        parts.append(f'<div class="verdict good">{text}</div>')
        parts.append(rows_html(out["columns"], out["rows"]))
        if len(out["rows"]) == pipeline.MAX_ROWS:
            parts.append(f'<div class="why">بنعرض أول {pipeline.MAX_ROWS} صف بس.</div>')
    elif out["ok"]:
        parts.append(f'<div class="verdict empty">{text}</div>')
    else:
        parts.append(f'<div class="verdict bad">{text}</div>')
        if not out["refused"]:
            parts.append(f'<div class="why" dir="ltr">{esc(out["error"])}</div>')
    parts.append("</div>")
    st.markdown("".join(parts), unsafe_allow_html=True)

    if out["sql"]:
        st.markdown('<div class="sql-label">الاستعلام اللي اتنفّذ</div>', unsafe_allow_html=True)
        st.code(out["sql"], language="sql", wrap_lines=True)


# ---------- the page ----------

# the mark: the letter ب drawn as one curve; its dot (in gold) stands for a piece of data
MARK = (
    '<svg class="mark" viewBox="0 0 54 54" aria-hidden="true">'
    '<rect width="54" height="54" rx="12" fill="#2B4C9B"/>'
    '<path d="M13 20 Q13 33 27 33 Q41 33 41 20" fill="none" stroke="white" stroke-width="5" stroke-linecap="round"/>'
    '<circle class="dot" cx="27" cy="42" r="4" fill="#E0B04A"/>'
    '</svg>'
)
st.markdown(f'<div class="mast">{MARK}<div><div class="name"><h1>بيان</h1><span class="latin">Bayan</span></div>'
            '<p>اسأل داتابيز الجامعة بالفصحى أو بالمصري. بنقرا الداتا بس، ومش بنعدّل فيها.</p></div></div>',
            unsafe_allow_html=True)

with st.spinner("بنحمّل الموديل، أول مرة بس، حوالي دقيقة..."):
    try:
        adapter = load_model()
    except pipeline.llm.NotEnoughGPUMemory as e:
        st.error("كارت الشاشة مش فاضي كفاية للموديل. غالبًا في نسخة تانية من البرنامج شغالة: "
                 "اقفل كل نوافذ الـ terminal اللي فيها streamlit (Ctrl+C) وشغّله مرة واحدة بس.")
        st.caption(str(e))
        st.stop()
if adapter is None:
    st.warning("الـ adapter مش موجود: الإجابات جاية من الموديل الأساسي من غير التدريب بتاعنا.")

with st.form("ask", border=False):  # a form, so pressing Enter also sends the question
    st.text_input("سؤالك", key="question", placeholder="مثلًا: كام طالب في قسم نظم المعلومات؟")
    sent = st.form_submit_button("اسأل", type="primary")

st.pills("أو جرّب سؤال من دول", list(EXAMPLES), key="example", on_change=pick_example)

if sent or st.session_state.pop("ask_now", False):
    with st.spinner("الموديل بيكتب الاستعلام..."):
        try:
            out = pipeline.answer(st.session_state.question.strip())
        except Exception as e:  # e.g. the GPU runs out of memory: show it, don't crash the page
            st.error(f"حصلت مشكلة في تشغيل الموديل: {e}")
            st.stop()
    st.session_state.setdefault("history", []).insert(0, out)
    show(out)
    earlier = st.session_state.history[1:]
else:
    earlier = st.session_state.get("history", [])

# the questions asked before, newest first
if earlier:
    with st.expander(f"أسئلة سألتها قبل كده ({len(earlier)})"):
        for old in earlier:
            st.markdown(f'<div class="earlier">{esc(old["question"])}: {esc(pipeline.message(old))}</div>',
                        unsafe_allow_html=True)

with st.expander("إزاي النظام بيشتغل"):
    st.markdown(
        "- **الموديل:** Qwen2.5-Coder-3B ومعاه LoRA دربناه على أسئلة Ar-Spider و1,500 سؤال بالمصري.\n"
        "- **الدقة:** 69.7% على أسئلة الاختبار، واتشغّلت مرة واحدة بس.\n"
        "- **الحماية:** الـ validator بيقبل SELECT بس، والداتابيز بتتفتح read-only، "
        "وSQLite نفسها بترفض أي كتابة. لو طبقة غلطت، اللي بعدها بتمسكها."
    )
    st.code(load_schema(), language="sql")
