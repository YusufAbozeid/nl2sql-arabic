-- University database schema for the Arabic NL-to-SQL project.
-- Table/column names are English; text values are Arabic.

PRAGMA foreign_keys = ON;

CREATE TABLE departments (
    dept_id          INTEGER PRIMARY KEY,
    name_ar          TEXT NOT NULL,          -- e.g. 'علوم الحاسب'
    name_en          TEXT NOT NULL,          -- e.g. 'Computer Science'
    building         TEXT NOT NULL,          -- e.g. 'مبنى أ'
    established_year INTEGER NOT NULL
);

CREATE TABLE instructors (
    instructor_id INTEGER PRIMARY KEY,
    full_name     TEXT NOT NULL,
    title         TEXT NOT NULL,             -- 'أستاذ' | 'أستاذ مشارك' | 'أستاذ مساعد' | 'مدرس'
    dept_id       INTEGER NOT NULL REFERENCES departments(dept_id),
    hire_date     TEXT NOT NULL,             -- ISO date 'YYYY-MM-DD'
    salary        INTEGER NOT NULL,          -- monthly, EGP
    email         TEXT NOT NULL UNIQUE
);

CREATE TABLE students (
    student_id      INTEGER PRIMARY KEY,
    full_name       TEXT NOT NULL,
    gender          TEXT NOT NULL,           -- 'ذكر' | 'أنثى'
    birth_date      TEXT NOT NULL,           -- ISO date
    city            TEXT NOT NULL,           -- e.g. 'القاهرة'
    dept_id         INTEGER NOT NULL REFERENCES departments(dept_id),
    enrollment_year INTEGER NOT NULL,        -- year the student joined
    status          TEXT NOT NULL,           -- 'منتظم' | 'متخرج' | 'موقوف'
    gpa             REAL,                    -- cumulative, 0.0-4.0; NULL if no graded courses yet
    email           TEXT NOT NULL UNIQUE
);

CREATE TABLE courses (
    course_id     INTEGER PRIMARY KEY,
    code          TEXT NOT NULL UNIQUE,      -- e.g. 'CS101'
    title_ar      TEXT NOT NULL,             -- e.g. 'مقدمة في البرمجة'
    title_en      TEXT NOT NULL,
    credits       INTEGER NOT NULL,          -- credit hours (2-4)
    level         INTEGER NOT NULL,          -- study year 1-4
    dept_id       INTEGER NOT NULL REFERENCES departments(dept_id),
    instructor_id INTEGER REFERENCES instructors(instructor_id)   -- NULL = not assigned
);

CREATE TABLE course_prerequisites (
    course_id       INTEGER NOT NULL REFERENCES courses(course_id),
    prereq_course_id INTEGER NOT NULL REFERENCES courses(course_id),
    PRIMARY KEY (course_id, prereq_course_id)
);

CREATE TABLE semesters (
    semester_id INTEGER PRIMARY KEY,
    name_ar     TEXT NOT NULL,               -- e.g. 'خريف 2024'
    term        TEXT NOT NULL,               -- 'خريف' | 'ربيع' | 'صيفي'
    year        INTEGER NOT NULL,
    start_date  TEXT NOT NULL,
    end_date    TEXT NOT NULL
);

CREATE TABLE enrollments (
    enrollment_id INTEGER PRIMARY KEY,
    student_id    INTEGER NOT NULL REFERENCES students(student_id),
    course_id     INTEGER NOT NULL REFERENCES courses(course_id),
    semester_id   INTEGER NOT NULL REFERENCES semesters(semester_id),
    grade_numeric INTEGER,                   -- 0-100; NULL when status = 'منسحب'
    grade_letter  TEXT,                      -- 'A'|'B'|'C'|'D'|'F'; NULL when withdrawn
    status        TEXT NOT NULL,             -- 'ناجح' | 'راسب' | 'منسحب'
    UNIQUE (student_id, course_id, semester_id)
);

CREATE INDEX idx_enr_student  ON enrollments(student_id);
CREATE INDEX idx_enr_course   ON enrollments(course_id);
CREATE INDEX idx_enr_semester ON enrollments(semester_id);
