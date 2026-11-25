# خطة مشروع: Arabic Natural Language → SQL

> المشروع رقم 3 من ملف `Machine learning Projects.pdf` — مع إضافتنا: السؤال بيدخل **بالعربي** (فصحى + عامية مصرية)، والـ SQL بيتنفذ عادي على الداتابيز.
>
> القاعدة: **كل سطر كود بنكتبه بإيدينا ولازم نعرف نشرحه.** الخطة دي بتقول *إيه* و*ليه*، مش بتكتب الكود.

---

## 1. المطلوب بالظبط (من البريف)

| المطلوب | يعني إيه عندنا |
|---|---|
| تحويل سؤال لـ SQL قابل للتنفيذ | سؤال عربي → `SELECT` صحيح على SQLite |
| فهم الـ schema | نوصل للموديل الجداول والأعمدة والعلاقات + معانيها بالعربي |
| تنفيذ read-only بس | مفيش أي `INSERT/UPDATE/DELETE/DROP` يعدي أبداً |
| رجوع النتيجة + شرح مختصر | جدول النتيجة + جملة عربي بتشرح الكويري عمل إيه |
| طلب توضيح لو السؤال غامض | "تقصد درجات الترم ده ولا كل الترمات؟" |
| تقييم | Exact Match + Execution Accuracy + Syntax validity (منفصلين) + Error categories + Latency |
| Gold SQL | كل سؤال عندنا معاه الـ SQL الصح اللي كتبناه وراجعناه |
| فصل dev عن test | الـ test مايتلمسش غير في التقييم النهائي |

**التسليم:** schema الداتابيز، ملف أسئلة+SQL للتقييم، الأبلكيشن/النوتبوك، أمثلة SQL متولدة، جدول النتائج، error analysis، ديمو.

---

## 2. الأركتكتشر العام

```
 ┌───────────────┐
 │  سؤال المستخدم │  "مين أعلى ٣ طلاب في مادة قواعد البيانات؟"
 └──────┬────────┘
        ▼
 ┌──────────────────────┐
 │ 1. Arabic Normalizer │  توحيد الألف/الياء/التاء المربوطة، شيل التشكيل والتطويل،
 └──────┬───────────────┘  تحويل الأرقام ٠١٢ → 012
        ▼
 ┌──────────────────────┐
 │ 2. Schema Linker     │  يحدد الجداول/الأعمدة/القيم اللي السؤال بيتكلم عنها
 └──────┬───────────────┘  (قاموس مرادفات عربي + بحث في القيم الموجودة في الداتا)
        ▼
 ┌──────────────────────┐
 │ 3. Prompt Builder    │  schema مختصر + وصف عربي + few-shot examples مشابهة
 └──────┬───────────────┘
        ▼
 ┌──────────────────────┐
 │ 4. LLM               │  يطلع SQL  ── أو ── سؤال توضيح لو غامض
 └──────┬───────────────┘
        ▼
 ┌──────────────────────┐
 │ 5. SQL Validator     │  parse بـ sqlglot → SELECT واحد بس، جداول مسموحة بس، LIMIT
 └──────┬───────────────┘
        ▼                      ┌──── لو فيه error ────┐
 ┌──────────────────────┐      │  نرجع الـ error للـ   │
 │ 6. Safe Executor     │ ───► │  LLM مرة/مرتين للتصحيح │
 └──────┬───────────────┘      └──────────────────────┘
        ▼                       (SQLite read-only + timeout)
 ┌──────────────────────┐
 │ 7. Answer Formatter  │  جدول النتيجة + شرح عربي مختصر
 └──────┬───────────────┘
        ▼
 ┌──────────────────────┐
 │ 8. UI (Streamlit)    │  RTL، بيعرض السؤال، الـ SQL، النتيجة، الشرح
 └──────────────────────┘

 وبالتوازي:  Evaluation Harness  ← يشغّل كل الـ pipeline على ملف الأسئلة ويطلع الجداول
```

كل مربع = **module منفصل في ملف لوحده** بـ input/output واضحين. ده بيسهل إن كل واحد يشتغل على جزء، وبيسهل المناقشة ("الفانكشن دي بتاخد إيه وبترجع إيه؟").

---

## 3. الداتا: هنجيبها منين؟

> ✅ **تحديث:** الداتا اتعملت خلاص في فولدر `data/`: الداتابيز (`university.db`، 7 جداول) و192 سؤال تقييم (`questions.jsonl`). كل القرارات وأسبابها في [`data/DATA_NOTES.md`](data/DATA_NOTES.md). الـ schema الفعلي فيه جدول زيادة اسمه `course_prerequisites`، وفيه شوية أعمدة مختلفة عن المقترح تحت، فالمرجع هو `data/schema.sql`.

محتاجين **3 حاجات مختلفة**، ومهم نفرّق بينهم:

### 3.1 الداتابيز نفسها (الجداول والصفوف)
**الاقتراح: نبنيها بنفسنا — داتابيز جامعة (SQLite).**

```
departments  (dept_id, name_ar, name_en, building)
instructors  (instructor_id, full_name, dept_id → departments, hire_date, title)
students     (student_id, full_name, gender, birth_date, city, dept_id → departments, enrollment_year, gpa)
courses      (course_id, code, title_ar, title_en, credits, dept_id → departments, instructor_id → instructors)
semesters    (semester_id, name, year, term)          -- خريف/ربيع/صيفي
enrollments  (enrollment_id, student_id → students, course_id → courses, semester_id → semesters,
              grade_numeric, grade_letter, status)    -- ناجح/راسب/منسحب
```

- **أسماء الجداول والأعمدة بالإنجليزي** (ده الطبيعي في أي شركة، والموديلات بتكتب SQL أحسن كده)، **والقيم عربي** (أسماء طلاب، مدن، أسماء مواد). ده بالظبط التحدي الحقيقي: سؤال عربي ← schema إنجليزي ← قيم عربي.
- **نملأ الداتا إزاي:** سكريبت Python بنكتبه بإيدينا، بيستخدم مكتبة `Faker` بلوكال عربي (`ar_EG` — نتأكد إنه موجود في النسخة اللي عندنا) + قوائم بنكتبها إحنا (أسماء مواد، أقسام، مدن مصرية). مع `random.seed` ثابت عشان الداتا تبقى reproducible.
- **الحجم:** حوالي 8 أقسام، 40 دكتور، 500 طالب، 60 مادة، 6 ترمات، ~5000 enrollment. كفاية جداً.
- **ليه ماناخدش داتابيز جاهزة؟** عشان إحنا اللي فاهمين كل عمود، والمناقشة هتبقى أسهل، وده اللي البريف بيقترحه أصلاً.

### 3.2 أسئلة التقييم (السؤال العربي + الـ Gold SQL)
**ده أهم وأتعب جزء — وإحنا اللي هنكتبه بإيدينا.**

- **العدد:** ~200 سؤال. كل واحد فينا يكتب ~50.
- **الشكل:** ملف `questions.jsonl`، كل سطر:
  ```json
  {"id": "q017", "question": "كام طالب ساقط في مادة البرمجة الترم اللي فات؟",
   "dialect": "egyptian", "difficulty": "medium",
   "skills": ["join", "filter", "aggregation"],
   "gold_sql": "SELECT COUNT(*) FROM ...", "split": "dev"}
  ```
- **التنوع المطلوب** (البريف بيطلبه صراحة): filtering، aggregation، joins، group by، order by/top-k، nested queries. + **أسئلة غامضة** عن قصد (عشان نختبر طلب التوضيح) + **أسئلة مش ممكن تتجاوب** من الداتابيز (المفروض النظام يقول "مش موجود").
- **التنوع اللغوي (إضافتنا):** نفس المعنى بأكتر من صيغة — فصحى ("ما عدد الطلاب...") وعامية ("كام طالب...") — عشان نقيس الفرق.
- **الـ split:** ~120 dev (نجرّب ونحسّن عليهم) / ~80 test (**مقفولين** لحد آخر أسبوع). نقسم قبل ما نبدأ أي تجارب ونسجل ده.
- **مراجعة:** كل Gold SQL لازم يتنفذ ويرجع نتيجة منطقية، وواحد تاني من الفريق يراجعه (cross-review).

### 3.3 داتا للتقييم المتقدم (اختياري — بونص)
- **Spider** (المذكور في البريف): subset من الـ dev set بتاعه لاختبار **schemas مختلفة مش شافها الموديل**.
- **Ar-Spider**: نسخة عربي من Spider اتعملت في بحث سنة 2024 — **لازم نتأكد إنها متاحة للتحميل ورخصتها** قبل ما نعتمد عليها. لو مش متاحة، نترجم إحنا ~50 سؤال من Spider ونراجعهم.
- ده بيدينا نقطة قوية في المناقشة: "جربنا على schema بتاعتنا وعلى schemas جديدة".

---

## 4. تفاصيل كل Module (والأسئلة اللي هتتسأل فيها)

### 4.1 Arabic Normalizer
- توحيد `أ إ آ → ا`، `ى → ي`، `ة → ه` (بحذر — نطبقه على المقارنة مش على العرض)، شيل التشكيل والتطويل `ـ`، أرقام عربي-هندي → إنجليزي.
- **مهم:** نفس الـ normalization لازم يتطبق على **قيم الداتابيز** وقت البحث عن القيم (مثلاً عمود `full_name_norm` أو فانكشن SQL مخصصة)، وإلا "محمّد" مش هيطابق "محمد".
- *سؤال مناقشة متوقع:* ليه مانبعتش السؤال زي ما هو للـ LLM؟ → عشان الـ schema linking والبحث في القيم بيبقى string matching ومش هيشتغل من غير توحيد.

### 4.2 Schema Linker
- **قاموس مرادفات** بنكتبه إحنا (`schema_glossary.yaml`):
  `grade_numeric: [درجة, درجات, الدرجة, مجموع]`، `courses: [مادة, مواد, كورس, كورسات]`، `status=راسب: [ساقط, سقط, شايل]`...
- **Value linking:** لو السؤال فيه "قواعد البيانات" ندوّر عليها في `courses.title_ar` ونقول للموديل القيمة الصح الموجودة فعلاً.
- (تحسين لاحق) embeddings بموديل multilingual عشان نختار الجداول المناسبة لو الـ schema كبير.
- *ليه مهم:* أغلب أخطاء Text-to-SQL بتبقى schema linking غلط — وده هيبان في الـ error analysis.

### 4.3 Prompt Builder
- **Baseline:** schema (الـ `CREATE TABLE` statements) + السؤال + تعليمات "اكتب SELECT واحد بس لـ SQLite".
- **محسّن:** + وصف عربي لكل عمود + العلاقات (FKs) + 3-5 أمثلة few-shot من الـ **dev** set مختارة بالتشابه مع السؤال + نتيجة الـ schema linker.
- **Output format ثابت:** نطلب JSON `{"type": "sql" | "clarify" | "unanswerable", "sql": ..., "explanation_ar": ..., "question": ...}` عشان نعرف نـ parse.
- ⚠️ الـ few-shot examples **ماينفعش** تيجي من الـ test set.

### 4.4 LLM
خيارين، ونقترح نجرّب الاتنين ونقارن (مقارنة = نقطة قوية في التقرير):
- **API** (Claude / GPT / Gemini): أقوى في العربي والـ SQL، بس فيه تكلفة وانترنت.
- **Local** عن طريق Ollama (مثلاً موديل coder مفتوح زي Qwen-Coder): مجاني، بنقيس الـ latency بجد، بس أضعف.
- الكود يبقى فيه **interface واحد** (`generate(prompt) -> str`) وتحته implementation لكل provider — عشان نبدّل بسهولة.
- `temperature = 0` في التقييم عشان النتائج تتكرر.

### 4.5 SQL Validator (أمان — الدكتور هيركز هنا)
بنستخدم `sqlglot` نعمل parse للـ SQL ونمشي على الـ AST:
1. statement **واحد** بس (مفيش `;` بعدها حاجة).
2. نوعه `SELECT` (أو `WITH ... SELECT`) — أي حاجة تانية = رفض.
3. كل الجداول المذكورة موجودة في الـ whitelist.
4. مفيش `PRAGMA`, `ATTACH`, `load_extension`.
5. لو مفيش `LIMIT` نضيف `LIMIT 200`.
- نسجل كل رفض مع السبب (ده بيدخل في الـ error categories).

### 4.6 Safe Executor — **طبقتين حماية**، مش واحدة
1. فتح الداتابيز **read-only من مستوى SQLite نفسه**: `sqlite3.connect("file:university.db?mode=ro", uri=True)` — حتى لو الـ validator فوّت حاجة، الداتابيز مش هتقبل كتابة.
2. `set_authorizer` callback يرفض أي عملية غير القراءة.
3. **Timeout** عن طريق `set_progress_handler` عشان كويري تقيلة ماتعلقش السيستم.
4. **Self-correction:** لو الكويري طلعت error، نرجع رسالة الـ error للـ LLM ونطلب تصحيح (max 2 محاولات). نقيس: كام سؤال اتصلح بالطريقة دي؟
- *سؤال مناقشة متوقع:* "ليه طبقتين؟" → defense in depth: الـ validator ممكن يبقى فيه bug، الـ read-only mode ضمان من الـ engine نفسه.

### 4.7 Answer Formatter
- النتيجة كـ pandas DataFrame.
- الشرح العربي: إما من الـ LLM في نفس الـ call (`explanation_ar`) أو call تاني صغير. لو النتيجة فاضية نقول كده بوضوح بدل ما نألف.

### 4.8 UI
- **Streamlit** (أسهل) بـ CSS بسيط لـ `direction: rtl`.
- بيعرض: صندوق السؤال، الـ SQL المتولد (قابل للنسخ)، الجدول، الشرح، الوقت المستغرق لكل مرحلة، وزر "اعرض الـ schema".
- لو الرد `clarify` → يعرض سؤال التوضيح ويستنى رد المستخدم.

---

## 5. التقييم (Evaluation Harness)

سكريبت `evaluate.py` بياخد ملف الأسئلة + config (أنهي LLM، أنهي prompt strategy) ويطلع CSV + جداول.

| Metric | بيقيس إيه | إزاي |
|---|---|---|
| **Valid SQL rate** | الكويري بتتعمل لها parse وتتنفذ من غير error | sqlglot + execution |
| **Exact Match** | الـ SQL المتولد = الـ Gold شكلاً | نعمل normalize للاتنين بـ sqlglot (lowercase، ترتيب ثابت، شيل aliases) وبعدين نقارن |
| **Execution Accuracy** | النتيجة = نتيجة الـ Gold | نقارن الـ result sets (كـ multiset لو مفيش ORDER BY، وبالترتيب لو فيه) |
| **Clarification / abstention** | بيسأل لما السؤال غامض؟ بيرفض لما مفيش إجابة؟ | على الأسئلة المعلَّمة غامضة/مستحيلة |
| **Latency** | زمن كل مرحلة + الإجمالي | `time.perf_counter()` حوالين كل module |

**ليه Exact Match و Execution Accuracy الاتنين؟** نفس السؤال ممكن يتكتب بكذا SQL صح (Exact Match يظلمه)، وممكن SQL غلط يرجع نفس النتيجة بالصدفة (Execution Accuracy يجامله). عشان كده بنقيس الاتنين — وده سؤال مناقشة أكيد.

### التجارب (Ablation) — كل تجربة بتضيف حاجة واحدة
| # | الإعداد |
|---|---|
| E0 | Zero-shot: schema خام + السؤال |
| E1 | + وصف عربي للأعمدة والعلاقات |
| E2 | + few-shot examples (مختارة بالتشابه) |
| E3 | + schema/value linking (القاموس) |
| E4 | + self-correction loop |
| ×2 | كل ده على API model و local model |

**تحليلات إضافية (دي اللي بتميّز المشروع):**
- **فصحى vs عامية:** نفس الأسئلة بالصيغتين — الدقة بتفرق قد إيه؟
- **عربي vs إنجليزي:** نترجم الـ test set إنجليزي ونشوف العربي بيخسّر قد إيه.
- **حسب الصعوبة/المهارة:** joins vs aggregation vs nested.
- **Error categories:** schema linking غلط، join غلط، aggregation غلط، value مش متطابقة (مشكلة إملاء عربي)، سوء فهم للعامية، syntax error، غموض.

---

## 6. هيكل الريبو المقترح

```
nl2sql-arabic/
├── README.md
├── requirements.txt
├── .env.example                # مكان مفتاح الـ API (الـ .env نفسه في .gitignore)
├── data/
│   ├── schema.sql              # CREATE TABLE statements
│   ├── university.db           # (generated — مش بيترفع على git)
│   ├── schema_glossary.yaml    # المرادفات العربي
│   └── questions.jsonl         # الأسئلة + gold SQL + split
├── scripts/
│   ├── build_db.py             # ينشئ ويملأ الداتابيز (seed ثابت)
│   └── check_gold.py           # يتأكد إن كل gold SQL بيتنفذ
├── src/nl2sql/
│   ├── normalize.py
│   ├── schema_linker.py
│   ├── prompt_builder.py
│   ├── llm/ (base.py, api_client.py, ollama_client.py)
│   ├── validator.py
│   ├── executor.py
│   ├── pipeline.py             # بيربط كل اللي فوق
│   └── formatter.py
├── eval/
│   ├── evaluate.py
│   ├── metrics.py              # exact match + execution accuracy
│   └── results/                # CSVs + charts
├── app/streamlit_app.py
├── tests/                      # pytest: validator لازم يرفض DROP/DELETE...، normalizer...
└── report/
```

---

## 7. تقسيم الشغل على الـ 4

كل واحد **owner** لجزء، بس **كل الأربعة بيكتبوا أسئلة**، وكل Pull Request لازم يراجعه حد تاني ويفهمه (عشان الدكتور هيسأل أي حد عن أي سطر).

| العضو | الـ Ownership |
|---|---|
| **عضو 1 — Data** | تصميم الـ schema، `build_db.py`، الـ glossary، تنسيق ملف الأسئلة و`check_gold.py` |
| **عضو 2 — LLM & Prompting** | `llm/`، `prompt_builder.py`، اختيار الـ few-shot، تجارب E0→E2 |
| **عضو 3 — Arabic & Safety** | `normalize.py`، `schema_linker.py`، `validator.py`، `executor.py`، self-correction، الـ tests الأمنية |
| **عضو 4 — Eval & UI** | `metrics.py`، `evaluate.py`، الـ charts، `streamlit_app.py`، تجميع التقرير |

---

## 8. الخطة الزمنية (8 أسابيع — نظبطها على الـ deadline الحقيقي)

| الأسبوع | الهدف | الـ Deliverable |
|---|---|---|
| 1 | قراءة Spider paper + تصميم الـ schema + setup الريبو | `schema.sql`، README، توزيع المهام |
| 2 | بناء الداتابيز + كتابة أول 100 سؤال | `university.db`، `questions.jsonl` (نص)، `check_gold.py` |
| 3 | باقي الأسئلة + **قفل الـ test split** + Baseline (E0) شغال end-to-end في notebook | أول رقم Execution Accuracy |
| 4 | Validator + Executor الآمن + tests | كويري خطيرة = مرفوضة 100% |
| 5 | Normalizer + schema linking + few-shot (E1→E3) | جدول تحسن على الـ dev |
| 6 | Self-correction (E4) + local model + الـ clarification | جدول المقارنة الكامل على الـ dev |
| 7 | UI + تقييم نهائي على الـ **test** (مرة واحدة) + Spider/Ar-Spider لو فيه وقت | أرقام نهائية |
| 8 | Error analysis + التقرير + الديمو + بروفة مناقشة | التسليم |

---

## 9. أوراق نقراها

1. **Yu et al. 2018 — Spider** (الورقة المطلوبة في البريف): نفهم إزاي بيقيّموا وإيه تقسيم الصعوبة.
2. **Ar-Spider (2024)** — Text-to-SQL بالعربي: نشوف المشاكل اللي لقوها في العربي.
3. (اختياري) **DIN-SQL** و **DAIL-SQL** (2023): أفكار تقسيم المشكلة واختيار الـ few-shot — هنستلهم منها E2 و E4.

الريبورت لازم يلخّص لكل ورقة: المشكلة، الطريقة، التقييم، الـ limitations، وإزاي أثرت على شغلنا (البريف بيطلب ده).

---

## 10. أسئلة متوقعة في المناقشة (جهزوا إجاباتها)

- ليه SQLite؟ وإزاي ضمنتوا إن مفيش كتابة على الداتابيز؟
- إيه الفرق بين Exact Match و Execution Accuracy، وليه قستوا الاتنين؟
- الـ few-shot examples جت منين؟ وإزاي اتأكدتوا إن مفيش leakage من الـ test؟
- إيه أكتر نوع غلط الموديل بيعمله؟ وإيه اللي عملتوه عشان تقللوه؟
- العامية أثرت على الدقة قد إيه؟
- لو حد كتب "امسح كل الطلاب" إيه اللي هيحصل بالظبط، سطر بسطر؟
- لو الـ schema كبرت لـ 100 جدول، الحل بتاعكم هيفضل شغال؟
- إزاي حسبتوا الـ latency، وفين الوقت بيروح؟
