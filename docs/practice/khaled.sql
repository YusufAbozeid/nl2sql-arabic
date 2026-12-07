-- SQL Practice Solutions (docs/sql_practice.md) — Khaled
-- Database: data/university.db (dev questions only)

-- q001: كم عدد الطلاب في الجامعة؟
SELECT COUNT(*) FROM students;

-- q029: كم عدد الطلاب الذين ليس لهم معدل تراكمي بعد؟
SELECT COUNT(*) FROM students WHERE gpa IS NULL;

-- q051: كم عدد الطلاب الملتحقين في كل سنة؟
SELECT enrollment_year, COUNT(*) FROM students GROUP BY enrollment_year;

-- q060: كم عدد طلاب قسم علوم الحاسب؟
SELECT COUNT(*)
FROM students s
JOIN departments d ON s.dept_id = d.dept_id
WHERE d.name_ar = 'علوم الحاسب';

-- q064: من يدرّس مقرر تعلم الآلة؟
SELECT i.full_name
FROM courses c
JOIN instructors i ON c.instructor_id = i.instructor_id
WHERE c.title_ar = 'تعلم الآلة';

-- q066: ما متوسط درجات الطلاب في مقرر قواعد البيانات؟
-- Note: AVG ignores NULL (withdrawn students have grade_numeric = NULL)
SELECT AVG(e.grade_numeric)
FROM enrollments e
JOIN courses c ON e.course_id = c.course_id
WHERE c.title_ar = 'قواعد البيانات';

-- q058: كم عدد الطلاب في كل قسم؟
-- LEFT JOIN ensures departments with 0 students still appear
SELECT d.name_ar, COUNT(s.student_id)
FROM departments d
LEFT JOIN students s ON d.dept_id = s.dept_id
GROUP BY d.dept_id, d.name_ar;

-- q116: ما الأقسام التي يزيد عدد طلابها عن 70 طالباً؟
SELECT d.name_ar
FROM departments d
JOIN students s ON d.dept_id = s.dept_id
GROUP BY d.dept_id, d.name_ar
HAVING COUNT(s.student_id) > 70;

-- q094: ما المقررات التي تتطلب دراسة مقرر هياكل البيانات أولاً؟
SELECT c.title_ar
FROM course_prerequisites cp
JOIN courses c ON cp.course_id = c.course_id
JOIN courses p ON cp.prereq_course_id = p.course_id
WHERE p.title_ar = 'هياكل البيانات';

-- q127: ما المقررات التي لم يسجل فيها أي طالب؟
SELECT c.title_ar
FROM courses c
LEFT JOIN enrollments e ON c.course_id = e.course_id
WHERE e.enrollment_id IS NULL;

-- q135: ما أسماء الطلاب الذين رسبوا في أكثر من مقرر؟
-- DISTINCT course_id counts distinct failed courses (not repeat fails in the same course)
-- GROUP BY s.student_id handles duplicate student names ("محمد علي حسن")
SELECT s.full_name
FROM students s
JOIN enrollments e ON s.student_id = e.student_id
WHERE e.status = 'راسب'
GROUP BY s.student_id, s.full_name
HAVING COUNT(DISTINCT e.course_id) > 1;

-- q149: من أعضاء هيئة التدريس الذين يزيد راتبهم عن متوسط رواتب قسمهم؟
SELECT i.full_name
FROM instructors i
WHERE i.salary > (
    SELECT AVG(i2.salary)
    FROM instructors i2
    WHERE i2.dept_id = i.dept_id
);
