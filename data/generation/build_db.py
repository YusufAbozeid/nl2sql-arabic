"""
Data-generation tool (NOT part of the graded project code).

Builds data/university.db from data/schema.sql with synthetic but realistic
Arabic data. Deterministic: same SEED -> identical database.

Usage:  python data/generation/build_db.py
"""
import random
import sqlite3
from datetime import date, timedelta
from pathlib import Path

SEED = 2026
ROOT = Path(__file__).resolve().parents[1]          # .../data
DB_PATH = ROOT / "university.db"
SCHEMA_PATH = ROOT / "schema.sql"

rng = random.Random(SEED)

# --------------------------------------------------------------------------
# Reference data
# --------------------------------------------------------------------------
DEPARTMENTS = [
    # id, name_ar, name_en, building, established, n_students, n_instructors
    (1, "علوم الحاسب", "Computer Science", "مبنى أ", 1995, 100, 6),
    (2, "نظم المعلومات", "Information Systems", "مبنى أ", 2000, 80, 5),
    (3, "الذكاء الاصطناعي", "Artificial Intelligence", "مبنى ب", 2018, 90, 5),
    (4, "الرياضيات", "Mathematics", "مبنى ج", 1985, 40, 5),
    (5, "الفيزياء", "Physics", "مبنى ج", 1985, 30, 4),
    (6, "الهندسة الكهربائية", "Electrical Engineering", "مبنى د", 1990, 70, 5),
    (7, "إدارة الأعمال", "Business Administration", "مبنى هـ", 1992, 70, 5),
    (8, "اللغة الإنجليزية", "English Language", "مبنى هـ", 2005, 20, 3),
]

# code, title_ar, title_en, credits, level, difficulty_offset, prereq codes
COURSES = {
    1: [
        ("CS101", "مقدمة في البرمجة", "Introduction to Programming", 3, 1, 2, []),
        ("CS102", "هياكل البيانات", "Data Structures", 3, 2, -3, ["CS101"]),
        ("CS201", "الخوارزميات", "Algorithms", 3, 2, -6, ["CS102"]),
        ("CS202", "البرمجة الشيئية", "Object-Oriented Programming", 3, 2, 0, ["CS101"]),
        ("CS301", "نظم التشغيل", "Operating Systems", 3, 3, -4, ["CS102"]),
        ("CS302", "شبكات الحاسب", "Computer Networks", 3, 3, -1, []),
        ("CS303", "هندسة البرمجيات", "Software Engineering", 3, 3, 3, ["CS202"]),
        ("CS401", "الحوسبة السحابية", "Cloud Computing", 3, 4, 2, ["CS302"]),
        ("CS402", "أمن المعلومات", "Information Security", 3, 4, -2, ["CS302"]),
    ],
    2: [
        ("IS101", "مقدمة في نظم المعلومات", "Introduction to Information Systems", 3, 1, 5, []),
        ("IS201", "قواعد البيانات", "Databases", 3, 2, -2, []),
        ("IS202", "تحليل وتصميم النظم", "Systems Analysis and Design", 3, 2, 2, []),
        ("IS301", "قواعد البيانات المتقدمة", "Advanced Databases", 3, 3, -4, ["IS201"]),
        ("IS302", "تطوير تطبيقات الويب", "Web Application Development", 3, 3, 3, []),
        ("IS401", "ذكاء الأعمال", "Business Intelligence", 3, 4, 1, ["IS301"]),
        ("IS402", "إدارة المشروعات التقنية", "IT Project Management", 2, 4, 4, []),
    ],
    3: [
        ("AI101", "مقدمة في الذكاء الاصطناعي", "Introduction to Artificial Intelligence", 3, 1, 3, []),
        ("AI201", "تعلم الآلة", "Machine Learning", 3, 2, -5, ["AI101", "MA201"]),
        ("AI301", "التعلم العميق", "Deep Learning", 3, 3, -6, ["AI201"]),
        ("AI302", "معالجة اللغات الطبيعية", "Natural Language Processing", 3, 3, -3, ["AI201"]),
        ("AI303", "الرؤية بالحاسب", "Computer Vision", 3, 3, -3, ["AI201"]),
        ("AI401", "التعلم المعزز", "Reinforcement Learning", 3, 4, -7, ["AI301"]),
        ("AI402", "أخلاقيات الذكاء الاصطناعي", "AI Ethics", 2, 4, 6, []),
    ],
    4: [
        ("MA101", "التفاضل والتكامل 1", "Calculus I", 3, 1, -2, []),
        ("MA102", "التفاضل والتكامل 2", "Calculus II", 3, 1, -6, ["MA101"]),
        ("MA201", "الجبر الخطي", "Linear Algebra", 3, 2, -3, []),
        ("MA202", "الاحتمالات والإحصاء", "Probability and Statistics", 3, 2, -2, []),
        ("MA203", "الرياضيات المتقطعة", "Discrete Mathematics", 3, 2, -1, []),
        ("MA301", "التحليل العددي", "Numerical Analysis", 3, 3, -4, ["MA201"]),
        ("MA401", "بحوث العمليات", "Operations Research", 3, 4, 0, []),
    ],
    5: [
        ("PH101", "الفيزياء العامة 1", "General Physics I", 4, 1, -1, []),
        ("PH102", "الفيزياء العامة 2", "General Physics II", 4, 1, -3, ["PH101"]),
        ("PH201", "الميكانيكا الكلاسيكية", "Classical Mechanics", 3, 2, -5, []),
        ("PH202", "الكهرومغناطيسية", "Electromagnetism", 3, 2, -5, []),
        ("PH301", "فيزياء الكم", "Quantum Physics", 3, 3, -9, []),
        ("PH401", "فيزياء الحالة الصلبة", "Solid State Physics", 3, 4, -4, []),
    ],
    6: [
        ("EE101", "الدوائر الكهربائية 1", "Electric Circuits I", 4, 1, -2, []),
        ("EE201", "الإلكترونيات", "Electronics", 3, 2, -4, ["EE101"]),
        ("EE202", "الإشارات والنظم", "Signals and Systems", 3, 2, -5, []),
        ("EE301", "نظم التحكم", "Control Systems", 3, 3, -4, ["EE202"]),
        ("EE302", "الاتصالات", "Communications", 3, 3, -2, []),
        ("EE401", "الطاقة المتجددة", "Renewable Energy", 3, 4, 3, []),
    ],
    7: [
        ("BA101", "مبادئ الإدارة", "Principles of Management", 3, 1, 6, []),
        ("BA102", "مبادئ المحاسبة", "Principles of Accounting", 3, 1, 0, []),
        ("BA201", "التسويق", "Marketing", 3, 2, 5, []),
        ("BA202", "الاقتصاد الجزئي", "Microeconomics", 3, 2, -1, []),
        ("BA301", "الإدارة المالية", "Financial Management", 3, 3, -2, ["BA102"]),
        ("BA302", "إدارة الموارد البشرية", "Human Resource Management", 3, 3, 4, []),
        ("BA401", "ريادة الأعمال", "Entrepreneurship", 2, 4, 5, []),
    ],
    8: [
        ("EN101", "اللغة الإنجليزية 1", "English I", 2, 1, 7, []),
        ("EN102", "اللغة الإنجليزية 2", "English II", 2, 1, 5, ["EN101"]),
        ("EN201", "الكتابة الأكاديمية", "Academic Writing", 2, 2, 2, []),
        ("EN301", "الترجمة", "Translation", 3, 3, 1, []),
        ("EN401", "الأدب الإنجليزي", "English Literature", 3, 4, 0, []),
    ],
}

# Courses that are never offered (zero enrollments) -> useful for NOT EXISTS questions
NEVER_OFFERED = {"AI401", "PH401", "CS401"}
# Courses with no assigned instructor (instructor_id NULL)
NO_INSTRUCTOR = {"AI401", "EN401"}

# Support courses each department's students also take
SUPPORT = {
    1: ["MA101", "MA201", "MA202", "MA203", "EN101", "EN102", "EN201"],
    2: ["MA101", "MA202", "MA203", "EN101", "EN102", "EN201", "BA101"],
    3: ["MA101", "MA201", "MA202", "CS101", "CS102", "EN101", "EN102"],
    4: ["CS101", "EN101", "PH101"],
    5: ["MA101", "MA102", "MA201", "EN101"],
    6: ["MA101", "MA102", "MA201", "PH101", "PH102", "EN101"],
    7: ["MA202", "EN101", "EN102", "EN201"],
    8: ["BA101", "EN201"],
}

MALE_FIRST = ["محمد", "أحمد", "محمود", "مصطفى", "عمر", "علي", "حسن", "حسين", "يوسف", "خالد",
              "إبراهيم", "عبد الرحمن", "عبد الله", "كريم", "طارق", "هشام", "وليد", "سامح", "أيمن",
              "تامر", "شريف", "مروان", "زياد", "آدم", "إسلام", "رامي", "باسم", "حازم", "ياسين",
              "أنس", "معاذ", "بلال", "سيف", "مازن", "عادل", "فادي", "نادر", "جمال", "عمرو", "حمزة"]
FEMALE_FIRST = ["مريم", "فاطمة", "سارة", "نور", "آية", "هبة", "منى", "ريم", "دينا", "ياسمين",
                "سلمى", "رحمة", "شهد", "ملك", "جنى", "حبيبة", "إسراء", "آلاء", "نهى", "رنا",
                "دعاء", "أسماء", "خديجة", "زينب", "هاجر", "مي", "لمياء", "نادين", "روان", "فرح",
                "بسمة", "إيمان", "هالة", "نرمين", "شيماء", "ولاء", "رضوى", "ندى", "علياء", "جميلة"]
FAMILY = ["عبد العزيز", "السيد", "إبراهيم", "حسن", "محمود", "عبد الحميد", "فؤاد", "سالم",
          "منصور", "الشريف", "عثمان", "رمضان", "شعبان", "عبد الفتاح", "زكي", "الجمال",
          "النجار", "الشافعي", "مرسي", "عيسى", "يونس", "سليمان", "حامد", "رشاد", "عاشور",
          "بدوي", "خليل", "عوض", "الصاوي", "المصري", "قاسم", "شاهين", "فهمي", "صبري", "حجازي"]

CITIES = [("القاهرة", 22), ("الجيزة", 14), ("الإسكندرية", 12), ("المنصورة", 6), ("طنطا", 5),
          ("الزقازيق", 5), ("أسيوط", 4), ("سوهاج", 3), ("المنيا", 3), ("بورسعيد", 3),
          ("الإسماعيلية", 3), ("السويس", 2), ("دمياط", 2), ("الفيوم", 3), ("بني سويف", 2),
          ("الأقصر", 2), ("أسوان", 2), ("شبين الكوم", 3), ("بنها", 2), ("كفر الشيخ", 2)]

# Fixed students (ids 1..8) so evaluation questions can reference them by name
FIXED_STUDENTS = [
    # name, gender, city, dept, enrollment_year, ability
    ("يوسف خالد عبد الرحمن", "ذكر", "القاهرة", 1, 2023, 88),
    ("مريم أحمد سالم", "أنثى", "الإسكندرية", 3, 2023, 93),
    ("عمر حسن إبراهيم", "ذكر", "الجيزة", 2, 2024, 70),
    ("سارة محمد فؤاد", "أنثى", "المنصورة", 1, 2022, 80),
    ("كريم مصطفى علي", "ذكر", "طنطا", 6, 2024, 58),
    ("نور الهدى سامي حسين", "أنثى", "أسيوط", 7, 2025, 75),
    ("محمد علي حسن", "ذكر", "القاهرة", 1, 2023, 66),   # duplicate name pair ->
    ("محمد علي حسن", "ذكر", "الزقازيق", 4, 2024, 77),  # ambiguity questions
]

# Fixed instructor at index 0 of each department (dept head-ish, senior)
FIXED_INSTRUCTORS = {
    1: ("هالة منصور الشريف", "أنثى"),
    2: ("طارق عبد الحميد زكي", "ذكر"),
    3: ("أيمن فؤاد سليمان", "ذكر"),
    4: ("منى رشاد خليل", "أنثى"),
    5: ("عادل يونس حامد", "ذكر"),
    6: ("هشام عثمان بدوي", "ذكر"),
    7: ("دينا صبري فهمي", "أنثى"),
    8: ("نادين قاسم المصري", "أنثى"),
}

TITLES = [  # title, salary range, hire-year range
    ("أستاذ", (28000, 36000), (1998, 2008)),
    ("أستاذ مشارك", (20000, 27000), (2006, 2014)),
    ("أستاذ مساعد", (15000, 20000), (2012, 2019)),
    ("مدرس", (9000, 14000), (2018, 2025)),
]

# Semesters: (term, year, start, end, academic_year)
SEMESTERS = [
    ("خريف", 2023, "2023-09-23", "2024-01-18", 2023),
    ("ربيع", 2024, "2024-02-10", "2024-06-06", 2023),
    ("صيفي", 2024, "2024-07-06", "2024-08-22", 2023),
    ("خريف", 2024, "2024-09-21", "2025-01-16", 2024),
    ("ربيع", 2025, "2025-02-08", "2025-06-05", 2024),
    ("صيفي", 2025, "2025-07-05", "2025-08-21", 2024),
    ("خريف", 2025, "2025-09-20", "2026-01-15", 2025),
    ("ربيع", 2026, "2026-02-07", "2026-06-04", 2025),
    ("صيفي", 2026, "2026-07-04", "2026-08-20", 2025),
]

PASS_MARK = 50


def letter(g):
    if g >= 85:
        return "A"
    if g >= 75:
        return "B"
    if g >= 65:
        return "C"
    if g >= PASS_MARK:
        return "D"
    return "F"


POINTS = {"A": 4.0, "B": 3.0, "C": 2.0, "D": 1.0, "F": 0.0}


def rand_date(y0, y1):
    start = date(y0, 1, 1)
    end = date(y1, 12, 31)
    return (start + timedelta(days=rng.randint(0, (end - start).days))).isoformat()


def weighted_city():
    names, weights = zip(*CITIES)
    return rng.choices(names, weights=weights, k=1)[0]


def random_name(gender, taken):
    while True:
        first = rng.choice(MALE_FIRST if gender == "ذكر" else FEMALE_FIRST)
        father = rng.choice([n for n in MALE_FIRST if n != first])
        name = f"{first} {father} {rng.choice(FAMILY)}"
        if name not in taken:
            taken.add(name)
            return name


def main():
    if DB_PATH.exists():
        DB_PATH.unlink()
    con = sqlite3.connect(DB_PATH)
    con.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
    cur = con.cursor()

    # ---- departments
    for d in DEPARTMENTS:
        cur.execute("INSERT INTO departments VALUES (?,?,?,?,?)", d[:5])

    # ---- instructors
    taken_names = {s[0] for s in FIXED_STUDENTS}
    instructors_by_dept = {}
    iid = 0
    for dept_id, *_rest in DEPARTMENTS:
        n_inst = _rest[-1]
        instructors_by_dept[dept_id] = []
        for k in range(n_inst):
            iid += 1
            if k == 0:
                name, _g = FIXED_INSTRUCTORS[dept_id]
                taken_names.add(name)
                title_idx = 0
            else:
                name = random_name(rng.choice(["ذكر", "أنثى"]), taken_names)
                title_idx = min(3, rng.choice([1, 1, 2, 2, 2, 3, 3]))
            title, (s0, s1), (h0, h1) = TITLES[title_idx]
            cur.execute("INSERT INTO instructors VALUES (?,?,?,?,?,?,?)",
                        (iid, name, title, dept_id, rand_date(h0, h1),
                         rng.randrange(s0, s1, 250), f"staff{iid:03d}@uni.edu.eg"))
            instructors_by_dept[dept_id].append(iid)
    # newest AI instructor gets no course (for "instructors with no courses" questions)
    idle_instructor = instructors_by_dept[3][-1]
    cur.execute("UPDATE instructors SET title='مدرس', hire_date='2025-10-01', salary=9500 "
                "WHERE instructor_id=?", (idle_instructor,))

    # ---- courses
    course_id_by_code = {}
    course_info = {}
    cid = 0
    for dept_id, clist in COURSES.items():
        pool = [i for i in instructors_by_dept[dept_id] if i != idle_instructor]
        for k, (code, t_ar, t_en, credits, level, diff, prereqs) in enumerate(clist):
            cid += 1
            inst = None if code in NO_INSTRUCTOR else pool[k % len(pool)]
            cur.execute("INSERT INTO courses VALUES (?,?,?,?,?,?,?,?)",
                        (cid, code, t_ar, t_en, credits, level, dept_id, inst))
            course_id_by_code[code] = cid
            course_info[code] = dict(id=cid, credits=credits, level=level, diff=diff,
                                     prereqs=prereqs, dept=dept_id)
    for code, info in course_info.items():
        for p in info["prereqs"]:
            cur.execute("INSERT INTO course_prerequisites VALUES (?,?)",
                        (info["id"], course_id_by_code[p]))

    # ---- semesters
    for sid, (term, year, s, e, _ay) in enumerate(SEMESTERS, start=1):
        cur.execute("INSERT INTO semesters VALUES (?,?,?,?,?,?)",
                    (sid, f"{term} {year}", term, year, s, e))

    # ---- students
    students = []  # dicts
    for name, gender, city, dept, ey, ability in FIXED_STUDENTS:
        students.append(dict(name=name, gender=gender, city=city, dept=dept, ey=ey,
                             ability=ability))
    for dept_id, _ar, _en, _b, _y, n_students, _ni in DEPARTMENTS:
        existing = sum(1 for s in students if s["dept"] == dept_id)
        for _ in range(n_students - existing):
            gender = rng.choice(["ذكر", "أنثى"])
            students.append(dict(
                name=random_name(gender, taken_names), gender=gender, city=weighted_city(),
                dept=dept_id, ey=rng.choices([2020, 2021, 2022, 2023, 2024, 2025, 2026],
                                             weights=[6, 10, 16, 18, 20, 18, 12])[0],
                ability=max(35, min(97, rng.gauss(75, 10)))))

    # status: graduated if cohort finished 4 years before Fall 2026; some suspended
    for s in students:
        s["suspend_after"] = None
        if s["ey"] <= 2022:
            s["status"] = "متخرج"
        else:
            s["status"] = "منتظم"
        if s["name"] not in {f[0] for f in FIXED_STUDENTS} and s["ey"] >= 2022 and rng.random() < 0.05:
            s["status"] = "موقوف"
            s["suspend_after"] = rng.randint(1, 6)  # stops after N semesters in data

    # ---- enrollments
    eid = 0
    enroll_rows = []
    for stu_id, s in enumerate(students, start=1):
        passed, taken_sems = set(), 0
        curriculum = [c for c, i in course_info.items()
                      if i["dept"] == s["dept"] and c not in NEVER_OFFERED]
        curriculum += [c for c in SUPPORT[s["dept"]] if c not in curriculum]
        for sem_id, (term, _y, _s, _e, ay) in enumerate(SEMESTERS, start=1):
            level = ay - s["ey"] + 1
            if level < 1 or level > 4:
                continue
            if s["suspend_after"] is not None and taken_sems >= s["suspend_after"]:
                break
            if term == "صيفي":
                if rng.random() > 0.3:
                    continue
                k = 1
            else:
                k = rng.randint(2, 4)
            cands = [c for c in curriculum
                     if c not in passed and course_info[c]["level"] <= level
                     and all(p in passed for p in course_info[c]["prereqs"])]
            cands.sort(key=lambda c: (course_info[c]["level"], rng.random()))
            chosen = cands[:k]
            if not chosen:
                continue
            taken_sems += 1
            for c in chosen:
                eid += 1
                if rng.random() < 0.04:
                    enroll_rows.append((eid, stu_id, course_info[c]["id"], sem_id,
                                        None, None, "منسحب"))
                    continue
                g = round(s["ability"] + course_info[c]["diff"] + rng.gauss(0, 9))
                g = max(0, min(100, g))
                lt = letter(g)
                status = "ناجح" if g >= PASS_MARK else "راسب"
                if status == "ناجح":
                    passed.add(c)
                enroll_rows.append((eid, stu_id, course_info[c]["id"], sem_id, g, lt, status))

    # ---- insert students with computed GPA
    credits_by_cid = {i["id"]: i["credits"] for i in course_info.values()}
    for stu_id, s in enumerate(students, start=1):
        rows = [r for r in enroll_rows if r[1] == stu_id and r[5] is not None]
        if rows:
            tot = sum(credits_by_cid[r[2]] for r in rows)
            gpa = round(sum(POINTS[r[5]] * credits_by_cid[r[2]] for r in rows) / tot, 2)
        else:
            gpa = None
        birth_year = s["ey"] - 18 - (1 if rng.random() < 0.25 else 0)
        cur.execute("INSERT INTO students VALUES (?,?,?,?,?,?,?,?,?,?)",
                    (stu_id, s["name"], s["gender"], rand_date(birth_year, birth_year),
                     s["city"], s["dept"], s["ey"], s["status"], gpa,
                     f"s{s['ey']}{stu_id:04d}@std.uni.edu.eg"))
    cur.executemany("INSERT INTO enrollments VALUES (?,?,?,?,?,?,?)", enroll_rows)

    con.commit()
    for t in ["departments", "instructors", "students", "courses",
              "course_prerequisites", "semesters", "enrollments"]:
        print(f"{t:22s} {con.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0]}")
    con.close()
    print(f"Wrote {DB_PATH}")


if __name__ == "__main__":
    main()
