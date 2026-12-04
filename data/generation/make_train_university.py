"""
Data-generation tool (NOT part of the graded project code).

Builds IN-DOMAIN training questions on data/university.db, kept apart from the
192 dev/test questions in data/questions.jsonl.

Why: fine-tuning on Ar-Spider alone helped on Spider databases (+9 EX) but hurt on our
database (domain shift, see docs/EXPERIMENTS.md). The model needs to see OUR tables,
OUR Arabic values and OUR question style during training.

How:
- question templates (MSA + Egyptian phrasings) x real values read from the database
- every gold SQL is executed; queries that fail or return nothing are dropped
- LEAKAGE GUARD: a generated example is dropped if it uses the same string value AND
  returns the same rows as any dev/test gold query (i.e. it is the same question in
  other words). We never want a test question in the training set.

Output: data/train_university.jsonl  {id, template, dialect, question, sql}
Usage:  python data/generation/make_train_university.py
"""
import json
import random
import re
import sqlite3
from pathlib import Path

SEED = 2026
PER_TEMPLATE = 8          # max values per template
ROOT = Path(__file__).resolve().parents[1]
DB = f"file:{(ROOT / 'university.db').as_posix()}?mode=ro"
OUT = ROOT / "train_university.jsonl"

DEPT = "SELECT name_ar FROM departments"
CITY = "SELECT DISTINCT city FROM students"
COURSE = "SELECT title_ar FROM courses"
TAUGHT = "SELECT title_ar FROM courses WHERE instructor_id IS NOT NULL"
HAS_PREREQ = "SELECT DISTINCT c.title_ar FROM courses c JOIN course_prerequisites p ON c.course_id = p.course_id"
INSTR = "SELECT full_name FROM instructors"
TEACHER = "SELECT DISTINCT i.full_name FROM instructors i JOIN courses c ON c.instructor_id = i.instructor_id"
SEM = "SELECT name_ar FROM semesters"
TITLE = "SELECT DISTINCT title FROM instructors"
YEAR = "SELECT DISTINCT enrollment_year FROM students"
LEVEL = "SELECT DISTINCT level FROM courses"
LETTER = "SELECT DISTINCT grade_letter FROM enrollments WHERE grade_letter IS NOT NULL"

# (name, value query, SQL with {v}, [MSA phrasings], [Egyptian phrasings])
TEMPLATES = [
    ("dept_count_students", DEPT,
     "SELECT COUNT(*) FROM students s JOIN departments d ON s.dept_id = d.dept_id WHERE d.name_ar = '{v}'",
     ["كم عدد الطلاب في قسم {v}؟", "ما عدد طلاب قسم {v}؟"],
     ["قسم {v} فيه كام طالب؟", "كام طالب في {v}؟", "عايز أعرف عدد طلبة {v}"]),
    ("dept_instructors", DEPT,
     "SELECT i.full_name FROM instructors i JOIN departments d ON i.dept_id = d.dept_id WHERE d.name_ar = '{v}'",
     ["ما أسماء أعضاء هيئة التدريس في قسم {v}؟", "من هم أساتذة قسم {v}؟"],
     ["مين الدكاترة اللي في قسم {v}؟", "هاتلي أسامي دكاترة {v}"]),
    ("dept_avg_gpa", DEPT,
     "SELECT AVG(s.gpa) FROM students s JOIN departments d ON s.dept_id = d.dept_id WHERE d.name_ar = '{v}'",
     ["ما متوسط المعدل التراكمي لطلاب قسم {v}؟"],
     ["متوسط الـ GPA بتاع طلبة {v} كام؟", "طلبة {v} معدلهم في المتوسط كام؟"]),
    ("dept_courses", DEPT,
     "SELECT c.title_ar FROM courses c JOIN departments d ON c.dept_id = d.dept_id WHERE d.name_ar = '{v}'",
     ["ما المقررات التي يقدمها قسم {v}؟"],
     ["إيه المواد اللي بيقدمها قسم {v}؟", "وريني مواد {v}"]),
    ("dept_building", DEPT,
     "SELECT building FROM departments WHERE name_ar = '{v}'",
     ["في أي مبنى يقع قسم {v}؟"],
     ["قسم {v} في أنهي مبنى؟", "مبنى {v} فين؟"]),
    ("dept_max_salary", DEPT,
     "SELECT MAX(i.salary) FROM instructors i JOIN departments d ON i.dept_id = d.dept_id WHERE d.name_ar = '{v}'",
     ["ما أعلى راتب لعضو هيئة تدريس في قسم {v}؟"],
     ["أعلى مرتب في قسم {v} كام؟"]),
    ("dept_graduates", DEPT,
     "SELECT COUNT(*) FROM students s JOIN departments d ON s.dept_id = d.dept_id WHERE d.name_ar = '{v}' AND s.status = 'متخرج'",
     ["كم عدد الخريجين من قسم {v}؟"],
     ["كام واحد اتخرج من {v}؟", "قسم {v} خرّج كام طالب؟"]),
    ("dept_female", DEPT,
     "SELECT COUNT(*) FROM students s JOIN departments d ON s.dept_id = d.dept_id WHERE d.name_ar = '{v}' AND s.gender = 'أنثى'",
     ["كم عدد الطالبات في قسم {v}؟"],
     ["كام بنت في قسم {v}؟"]),
    ("dept_year", DEPT,
     "SELECT established_year FROM departments WHERE name_ar = '{v}'",
     ["متى تأسس قسم {v}؟"],
     ["قسم {v} اتعمل سنة كام؟"]),
    ("city_count", CITY,
     "SELECT COUNT(*) FROM students WHERE city = '{v}'",
     ["كم عدد الطلاب من {v}؟", "ما عدد الطلاب المقيمين في {v}؟"],
     ["كام طالب من {v}؟", "فيه كام طالب ساكن في {v}؟"]),
    ("city_high_gpa", CITY,
     "SELECT full_name FROM students WHERE city = '{v}' AND gpa > 3",
     ["ما أسماء طلاب {v} الذين يزيد معدلهم التراكمي عن 3؟"],
     ["مين طلبة {v} اللي الـ GPA بتاعهم فوق 3؟"]),
    ("city_avg_gpa", CITY,
     "SELECT AVG(gpa) FROM students WHERE city = '{v}'",
     ["ما متوسط المعدل التراكمي لطلاب {v}؟"],
     ["متوسط معدل طلبة {v} كام؟"]),
    ("course_teacher", TAUGHT,
     "SELECT i.full_name FROM courses c JOIN instructors i ON c.instructor_id = i.instructor_id WHERE c.title_ar = '{v}'",
     ["من يدرّس مقرر {v}؟", "من عضو هيئة التدريس المسؤول عن مقرر {v}؟"],
     ["مين اللي بيدرّس {v}؟", "مادة {v} مين الدكتور بتاعها؟"]),
    ("course_avg_grade", COURSE,
     "SELECT AVG(e.grade_numeric) FROM enrollments e JOIN courses c ON e.course_id = c.course_id WHERE c.title_ar = '{v}'",
     ["ما متوسط الدرجات في مقرر {v}؟"],
     ["متوسط الدرجات في مادة {v} كام؟"]),
    ("course_failed", COURSE,
     "SELECT COUNT(*) FROM enrollments e JOIN courses c ON e.course_id = c.course_id WHERE c.title_ar = '{v}' AND e.status = 'راسب'",
     ["كم عدد حالات الرسوب في مقرر {v}؟"],
     ["كام واحد سقط في {v}؟", "مادة {v} شالها كام طالب؟"]),
    ("course_credits", COURSE,
     "SELECT credits FROM courses WHERE title_ar = '{v}'",
     ["كم عدد الساعات المعتمدة لمقرر {v}؟"],
     ["مادة {v} كام ساعة؟"]),
    ("course_code", COURSE,
     "SELECT code FROM courses WHERE title_ar = '{v}'",
     ["ما كود مقرر {v}؟"],
     ["كود مادة {v} إيه؟"]),
    ("course_prereqs", HAS_PREREQ,
     "SELECT p.title_ar FROM course_prerequisites cp JOIN courses c ON cp.course_id = c.course_id JOIN courses p ON cp.prereq_course_id = p.course_id WHERE c.title_ar = '{v}'",
     ["ما المتطلبات السابقة لمقرر {v}؟"],
     ["لازم أخد إيه قبل {v}؟", "متطلبات مادة {v} إيه؟"]),
    ("course_enrollments", COURSE,
     "SELECT COUNT(*) FROM enrollments e JOIN courses c ON e.course_id = c.course_id WHERE c.title_ar = '{v}'",
     ["كم عدد التسجيلات في مقرر {v}؟"],
     ["كام تسجيل في مادة {v}؟"]),
    ("course_a_count", COURSE,
     "SELECT COUNT(*) FROM enrollments e JOIN courses c ON e.course_id = c.course_id WHERE c.title_ar = '{v}' AND e.grade_letter = 'A'",
     ["كم طالباً حصل على تقدير A في مقرر {v}؟"],
     ["كام واحد جاب A في {v}؟"]),
    ("instr_courses", TEACHER,
     "SELECT c.title_ar FROM courses c JOIN instructors i ON c.instructor_id = i.instructor_id WHERE i.full_name = '{v}'",
     ["ما المقررات التي يدرّسها {v}؟"],
     ["الدكتور {v} بيدرّس إيه؟", "إيه المواد اللي مع {v}؟"]),
    ("instr_dept", INSTR,
     "SELECT d.name_ar FROM instructors i JOIN departments d ON i.dept_id = d.dept_id WHERE i.full_name = '{v}'",
     ["إلى أي قسم ينتمي {v}؟"],
     ["{v} تبع أنهي قسم؟"]),
    ("instr_salary", INSTR,
     "SELECT salary FROM instructors WHERE full_name = '{v}'",
     ["ما راتب {v}؟"],
     ["مرتب {v} كام؟"]),
    ("instr_title", INSTR,
     "SELECT title FROM instructors WHERE full_name = '{v}'",
     ["ما الدرجة العلمية لـ {v}؟"],
     ["{v} درجته العلمية إيه؟"]),
    ("instr_hire", INSTR,
     "SELECT hire_date FROM instructors WHERE full_name = '{v}'",
     ["متى تم تعيين {v}؟"],
     ["{v} اتعين إمتى؟"]),
    ("sem_enrollments", SEM,
     "SELECT COUNT(*) FROM enrollments e JOIN semesters s ON e.semester_id = s.semester_id WHERE s.name_ar = '{v}'",
     ["كم عدد التسجيلات في فصل {v}؟"],
     ["كام تسجيل في ترم {v}؟"]),
    ("sem_students", SEM,
     "SELECT COUNT(DISTINCT e.student_id) FROM enrollments e JOIN semesters s ON e.semester_id = s.semester_id WHERE s.name_ar = '{v}'",
     ["كم طالباً سجّل في فصل {v}؟"],
     ["كام طالب نزّل مواد في ترم {v}؟"]),
    ("sem_avg_grade", SEM,
     "SELECT AVG(e.grade_numeric) FROM enrollments e JOIN semesters s ON e.semester_id = s.semester_id WHERE s.name_ar = '{v}'",
     ["ما متوسط الدرجات في فصل {v}؟"],
     ["متوسط الدرجات في ترم {v} كام؟"]),
    ("sem_failed", SEM,
     "SELECT COUNT(*) FROM enrollments e JOIN semesters s ON e.semester_id = s.semester_id WHERE s.name_ar = '{v}' AND e.status = 'راسب'",
     ["كم عدد حالات الرسوب في فصل {v}؟"],
     ["كام حالة سقوط في ترم {v}؟"]),
    ("title_count", TITLE,
     "SELECT COUNT(*) FROM instructors WHERE title = '{v}'",
     ["كم عدد أعضاء هيئة التدريس بدرجة {v}؟"],
     ["فيه كام دكتور درجته {v}؟"]),
    ("title_avg_salary", TITLE,
     "SELECT AVG(salary) FROM instructors WHERE title = '{v}'",
     ["ما متوسط راتب من يحمل درجة {v}؟"],
     ["الـ {v} بياخد في المتوسط كام؟"]),
    ("year_count", YEAR,
     "SELECT COUNT(*) FROM students WHERE enrollment_year = {v}",
     ["كم عدد الطلاب الذين التحقوا بالجامعة عام {v}؟"],
     ["كام طالب دخل الجامعة سنة {v}؟", "دفعة {v} فيها كام طالب؟"]),
    ("year_avg_gpa", YEAR,
     "SELECT AVG(gpa) FROM students WHERE enrollment_year = {v}",
     ["ما متوسط المعدل التراكمي لدفعة {v}؟"],
     ["دفعة {v} معدلها في المتوسط كام؟"]),
    ("level_courses", LEVEL,
     "SELECT COUNT(*) FROM courses WHERE level = {v}",
     ["كم عدد مقررات المستوى {v}؟"],
     ["سنة {v} فيها كام مادة؟"]),
    ("letter_count", LETTER,
     "SELECT COUNT(*) FROM enrollments WHERE grade_letter = '{v}'",
     ["كم مرة تم منح تقدير {v}؟"],
     ["كام مرة حد جاب {v}؟"]),
]


def literals(sql):
    return set(re.findall(r"'([^']*)'", sql))


def same_sql(a, b):
    # compare two queries ignoring case, spaces, quote style and a final ";"
    def norm(s):
        return " ".join(s.lower().replace('"', "'").split()).rstrip(";").strip()
    return norm(a) == norm(b)


def main():
    rng = random.Random(SEED)
    conn = sqlite3.connect(DB, uri=True)

    def rows(sql):
        return sorted(conn.execute(sql).fetchall(), key=repr)

    # leakage guard: (values used, result) of every dev/test gold query
    protected = []
    for line in open(ROOT / "questions.jsonl", encoding="utf-8"):
        q = json.loads(line)
        if q["gold_sql"]:
            protected.append((q["gold_sql"], literals(q["gold_sql"]), rows(q["gold_sql"])))

    out, dropped_empty, dropped_leak = [], 0, 0
    for name, value_sql, sql_t, msa, egy in TEMPLATES:
        values = [r[0] for r in conn.execute(value_sql)]
        rng.shuffle(values)
        for v in values[:PER_TEMPLATE]:
            sql = sql_t.format(v=v)
            res = rows(sql)
            if not res or res == [(None,)] or res == [(0,)]:
                dropped_empty += 1
                continue
            lits = literals(sql)
            # leak = the exact same query, OR the same string value with the same result.
            # (the first check was added after F3: templates with numbers, e.g. a year, have no
            # string value, so the second check alone let 2 copies of dev q019/q020 through)
            if any(same_sql(sql, p_sql) or (lits and lits & p_lits and res == p_rows)
                   for p_sql, p_lits, p_rows in protected):
                dropped_leak += 1
                continue
            for dialect, phrasings in (("msa", msa), ("egyptian", egy)):
                out.append({"template": name, "dialect": dialect,
                            "question": rng.choice(phrasings).format(v=v), "sql": sql})

    rng.shuffle(out)
    with open(OUT, "w", encoding="utf-8") as f:
        for n, r in enumerate(out, start=1):
            f.write(json.dumps({"id": f"tu{n:04d}", **r}, ensure_ascii=False) + "\n")
    print(f"{len(out)} training questions ({len(TEMPLATES)} templates) -> {OUT}")
    print(f"dropped: {dropped_empty} empty results, {dropped_leak} same as a dev/test question")


if __name__ == "__main__":
    main()
