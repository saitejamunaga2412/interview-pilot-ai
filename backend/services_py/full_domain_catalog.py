"""
Full-Domain Learning Architecture & Complete SQL Reference Course.

Hierarchy:
Domain -> Course -> Level -> Module -> Topic -> Lesson -> Example -> Practice -> Quiz -> Assessment -> Project

Honesty rule:
- Courses with complete multi-level lessons carry status = "COMPLETE" (currently: sql-complete).
- Courses built around existing curated lessons + starter modules carry status = "CURATED_STARTER" or "IN_AUTHORING".
Never label an incomplete course as complete.
"""
import re
import sqlite3
import time
from typing import Any, Dict, List, Optional


# ---------------------------------------------------------------------------
# Helper to build rich 16-part structured lessons cleanly
# ---------------------------------------------------------------------------
def _sql_lesson(
    topic_id: str,
    title: str,
    level_num: int,
    level_name: str,
    what_you_learn: List[str],
    prerequisites: List[str],
    simple_intro: str,
    detailed_explanation: str,
    how_it_works: str,
    syntax: str,
    examples: List[Dict[str, str]],
    step_by_step: List[str],
    real_world: str,
    common_mistakes: List[str],
    exercises: List[Dict[str, Any]],
    quiz: List[Dict[str, Any]],
    summary: str,
    next_topic: Optional[str],
    beginner_notes: str,
    intermediate_notes: str,
    advanced_notes: str,
    starter_sql: str = "",
) -> Dict[str, Any]:
    return {
        "topicId": topic_id,
        "courseId": "sql-complete",
        "domainId": "databases",
        "title": title,
        "category": "Databases",
        "levelNumber": level_num,
        "levelName": level_name,
        "difficulty": "Easy" if level_num <= 4 else ("Medium" if level_num <= 7 else "Hard"),
        "duration": "30 mins" if level_num <= 5 else "40 mins",
        "summary": simple_intro,
        "definition": simple_intro,
        "beginnerExplanation": detailed_explanation,
        "overview": real_world,
        "whatYouWillLearn": what_you_learn,
        "learningObjectives": what_you_learn,
        "prerequisites": prerequisites,
        "simpleIntroduction": simple_intro,
        "detailedExplanation": detailed_explanation,
        "howItWorks": how_it_works,
        "syntaxOrArchitecture": syntax,
        "examples": examples,
        "practicalExamples": examples,
        "stepByStepExamples": step_by_step,
        "stepByStep": step_by_step,
        "realWorldApplication": real_world,
        "commonMistakes": common_mistakes,
        "exercises": exercises,
        "quiz": quiz,
        "summaryRecap": summary,
        "nextRecommendedTopic": next_topic,
        "levels": {
            "beginner": beginner_notes,
            "intermediate": intermediate_notes,
            "advanced": advanced_notes,
        },
        "sqlPlaygroundStarter": starter_sql or (examples[0]["code"] if examples else "SELECT name, gpa FROM students;"),
        "conceptOverview": f"{simple_intro}\n\n{detailed_explanation}",
        "code": {"sql": syntax},
        "codeExamples": {"sql": syntax},
    }


# ---------------------------------------------------------------------------
# Complete 10-Level SQL Reference Course
# ---------------------------------------------------------------------------
SQL_LESSONS: List[Dict[str, Any]] = [
    _sql_lesson(
        topic_id="sql-l1-fundamentals",
        title="SQL Level 1: Relational Databases, Tables, Primary & Foreign Keys",
        level_num=1,
        level_name="SQL Fundamentals",
        what_you_learn=[
            "How relational databases organize records into tables, rows, and typed columns",
            "Why Primary Keys uniquely identify every record without duplicates",
            "How Foreign Keys connect related tables and enforce referential integrity",
        ],
        prerequisites=["None — beginner friendly starting lesson"],
        simple_intro="SQL (Structured Query Language) is the standard language for storing, querying, and protecting structured data inside relational tables.",
        detailed_explanation=(
            "A relational database stores each entity in a separate table rather than duplicating data in flat spreadsheets. "
            "Every column enforces a strict data type (INTEGER, TEXT/VARCHAR, REAL/DECIMAL, DATE/TIMESTAMP), every row represents one record, "
            "a PRIMARY KEY enforces uniqueness and non-null identity, and a FOREIGN KEY links child records safely to a parent table."
        ),
        how_it_works=(
            "When you insert a row with a foreign key (e.g., `enrollments.student_id`), the database engine checks whether that ID exists "
            "in the parent `students.id` index before committing the write."
        ),
        syntax=(
            "CREATE TABLE departments (\n"
            "  id INTEGER PRIMARY KEY,\n"
            "  name TEXT NOT NULL UNIQUE\n"
            ");\n\n"
            "CREATE TABLE students (\n"
            "  id INTEGER PRIMARY KEY,\n"
            "  name TEXT NOT NULL,\n"
            "  dept_id INTEGER,\n"
            "  gpa REAL,\n"
            "  FOREIGN KEY (dept_id) REFERENCES departments(id)\n"
            ");"
        ),
        examples=[
            {
                "title": "Inspecting Student & Department Schema",
                "scenario": "Query the pre-loaded students table to observe primary key `id` and foreign key `dept_id`.",
                "code": "SELECT id, name, dept_id, gpa FROM students;",
                "expected": "Returns 1 row per student with unique integer `id` and matching `dept_id`.",
            },
            {
                "title": "Listing Unique Departments",
                "scenario": "Inspect parent records referenced by `students.dept_id`.",
                "code": "SELECT id, name FROM departments ORDER BY id;",
                "expected": "Each department row has a unique primary key `id` referenced by students.",
            },
        ],
        step_by_step=[
            "1. Create parent lookup tables first (`departments`) with a PRIMARY KEY.",
            "2. Define typed columns (`NOT NULL`, `UNIQUE`) to block malformed writes.",
            "3. Reference `departments(id)` via `FOREIGN KEY (dept_id)` in child table `students`.",
        ],
        real_world="University placement portals store Students, Companies, and Job Applications in separate linked tables so updating a company name updates zero duplicate student rows.",
        common_mistakes=[
            "Storing comma-separated course IDs inside one text column instead of using a junction table.",
            "Omitting NOT NULL / PRIMARY KEY constraints and allowing duplicate ambiguous rows.",
        ],
        exercises=[
            {"id": "sql-e1", "type": "sql", "prompt": "Run a query in the SQL Sandbox below to display `id`, `name`, and `gpa` from `students`.", "hint": "Use SELECT id, name, gpa FROM students;"},
            {"id": "sql-e1b", "type": "fill_blank", "prompt": "A ______ key uniquely identifies each row in a table, whereas a ______ key references a row in another table.", "answer": "primary, foreign"},
        ],
        quiz=[
            {"question": "Which constraint prevents inserting a student referencing a non-existent department ID?", "options": ["UNIQUE", "FOREIGN KEY", "DEFAULT", "ORDER BY"], "correctOptionIndex": 1, "explanation": "FOREIGN KEY enforces referential integrity against the parent primary key."},
            {"question": "Which property MUST hold for a PRIMARY KEY column?", "options": ["Must be alphabetical", "Unique and NOT NULL", "Can repeat across rows", "Only exists in views"], "correctOptionIndex": 1, "explanation": "Primary keys uniquely identify every row and cannot contain NULL."},
        ],
        summary="Relational databases eliminate duplication by splitting entities into typed tables linked cleanly through Primary and Foreign Keys.",
        next_topic="sql-l2-basic-queries",
        beginner_notes="Think of a table like an Excel sheet where every column has one allowed data type and every row has a unique ID card (Primary Key).",
        intermediate_notes="Understand surrogate integer keys vs natural keys, plus CASCADE vs RESTRICT rules on `ON DELETE` foreign keys.",
        advanced_notes="Composite primary keys, clustered B-tree storage around PRIMARY KEY in InnoDB/SQLite ROWID tables, and foreign-key indexing overhead on writes.",
        starter_sql="SELECT id, name, dept_id, gpa FROM students;",
    ),
    _sql_lesson(
        topic_id="sql-l2-basic-queries",
        title="SQL Level 2: Basic Queries (SELECT, WHERE, IN, BETWEEN, LIKE, ORDER BY, NULL)",
        level_num=2,
        level_name="Basic SQL Queries",
        what_you_learn=[
            "Filtering rows using WHERE, AND, OR, IN, BETWEEN, and pattern matching LIKE",
            "Eliminating duplicate projections with DISTINCT and sorting via ORDER BY / LIMIT",
            "Handling three-valued NULL logic safely with IS NULL / IS NOT NULL",
        ],
        prerequisites=["sql-l1-fundamentals"],
        simple_intro="SELECT chooses which columns to return; WHERE chooses which rows qualify before sorting and pagination.",
        detailed_explanation=(
            "Logical SQL evaluation runs `FROM -> WHERE -> SELECT -> DISTINCT -> ORDER BY -> LIMIT`. "
            "Because `WHERE` runs before `SELECT`, you cannot reference a `SELECT` column alias inside `WHERE`. "
            "Always remember that `col = NULL` evaluates to UNKNOWN (falsy) in SQL — use `IS NULL` instead."
        ),
        how_it_works="The query engine scans or seeks matching rows via predicates (`AND`/`OR`/`IN`/`BETWEEN`/`LIKE`), sorts surviving rows by `ORDER BY`, and slices at `LIMIT`.",
        syntax=(
            "SELECT DISTINCT name, gpa\n"
            "FROM students\n"
            "WHERE dept_id IN (1, 2)\n"
            "  AND gpa BETWEEN 7.5 AND 9.8\n"
            "  AND email IS NOT NULL\n"
            "  AND name LIKE 'A%'\n"
            "ORDER BY gpa DESC\n"
            "LIMIT 10;"
        ),
        examples=[
            {
                "title": "Top CS Students Filtering Null Emails",
                "scenario": "Find students with GPA >= 8.0 and a valid email, ordered highest GPA first.",
                "code": "SELECT name, gpa, graduation_year FROM students WHERE gpa >= 8.0 AND email IS NOT NULL ORDER BY gpa DESC LIMIT 5;",
                "expected": "Top students sorted cleanly without NULL email leaks.",
            },
            {
                "title": "Pattern Matching + IN List",
                "scenario": "Find employees in Engineering or AI teams whose names contain 'a'.",
                "code": "SELECT name, role, salary FROM employees WHERE role IN ('Backend Engineer', 'AI Engineer') AND name LIKE '%a%' ORDER BY salary DESC;",
                "expected": "Matched engineering rows ordered by salary.",
            },
        ],
        step_by_step=[
            "1. Filter candidate rows early with `WHERE` and parenthesize mixed `AND`/`OR` predicates.",
            "2. Check missing values with `IS NULL` / `IS NOT NULL` rather than `= NULL`.",
            "3. Sort explicitly via `ORDER BY ... DESC` before applying `LIMIT`.",
        ],
        real_world="Candidate shortlisting dashboards filter GPA cutoffs, branch codes (`IN`), graduation year (`BETWEEN`), and missing resume links (`IS NOT NULL`).",
        common_mistakes=[
            "Writing `WHERE email != NULL` instead of `WHERE email IS NOT NULL` (returns zero rows!).",
            "Mixing `AND` and `OR` without parentheses, breaking operator precedence.",
        ],
        exercises=[
            {"id": "sql-e2", "type": "sql", "prompt": "Query `students` with `gpa BETWEEN 8.0 AND 10.0` ordered by `gpa DESC`.", "hint": "SELECT name, gpa FROM students WHERE gpa BETWEEN 8.0 AND 10.0 ORDER BY gpa DESC;"},
        ],
        quiz=[
            {"question": "What does `SELECT * FROM students WHERE email = NULL` return when 3 rows have NULL emails?", "options": ["All 3 rows", "Zero rows (UNKNOWN comparison)", "SyntaxError", "All rows"], "correctOptionIndex": 1, "explanation": "NULL is unknown; `= NULL` never evaluates to TRUE. Always use `IS NULL`."},
            {"question": "Why does `AND` bind tighter than `OR` matter in `WHERE dept = 'CS' OR dept = 'IT' AND gpa > 8`?", "options": ["It parses as CS OR (IT AND gpa > 8)", "Both conditions require gpa > 8", "It fails compilation", "OR always wins"], "correctOptionIndex": 0, "explanation": "Use parentheses: `(dept = 'CS' OR dept = 'IT') AND gpa > 8`."},
        ],
        summary="Master logical execution order (`FROM -> WHERE -> ORDER BY -> LIMIT`) and three-valued `IS NULL` semantics before combining tables.",
        next_topic="sql-l3-dml",
        beginner_notes="`SELECT` picks columns; `WHERE` picks rows; `ORDER BY` sorts them; `LIMIT` caps how many come back.",
        intermediate_notes="`LIKE 'abc%'` can still use a B-Tree index, whereas leading wildcards `LIKE '%abc%'` force a full table scan.",
        advanced_notes="SARGable predicates: wrapping indexed columns in functions like `LOWER(name) = 'alice'` disables standard index seeks unless expression indexes exist.",
        starter_sql="SELECT name, gpa, email FROM students WHERE gpa >= 8.0 AND email IS NOT NULL ORDER BY gpa DESC LIMIT 5;",
    ),
    _sql_lesson(
        topic_id="sql-l3-dml",
        title="SQL Level 3: Safe Data Manipulation (INSERT, UPDATE, DELETE)",
        level_num=3,
        level_name="Data Manipulation",
        what_you_learn=[
            "Inserting single and multi-row records cleanly with explicit column lists",
            "Safely updating and deleting rows scoped by selective `WHERE` predicates",
            "Preventing accidental full-table overwrites with transactions and dry-run SELECTs",
        ],
        prerequisites=["sql-l2-basic-queries"],
        simple_intro="INSERT creates rows, UPDATE modifies columns on matched rows, and DELETE removes matched rows — always guard UPDATE/DELETE with a verified WHERE clause.",
        detailed_explanation=(
            "Production bugs often happen when an `UPDATE` or `DELETE` runs without `WHERE`, mutating every row in the table. "
            "Safe workflow: first run a `SELECT` with your exact `WHERE` predicate to verify affected rows, then wrap writes in `BEGIN ... COMMIT` / `ROLLBACK`."
        ),
        how_it_works="DML statements acquire row/table locks (under MVCC/WAL), validate constraints/triggers, log undo/redo records, and commit atomically.",
        syntax=(
            "INSERT INTO students (id, name, dept_id, gpa, graduation_year, email)\n"
            "VALUES (99, 'New Student', 1, 8.7, 2026, 'new@uni.edu');\n\n"
            "UPDATE students SET gpa = 8.9 WHERE id = 99;\n"
            "DELETE FROM students WHERE id = 99;"
        ),
        examples=[
            {
                "title": "Pre-Check Before UPDATE",
                "scenario": "Preview exactly which employee records match before applying a targeted update.",
                "code": "SELECT id, name, salary FROM employees WHERE role = 'QA Engineer';",
                "expected": "Confirms narrow matching subset before writing UPDATE.",
            },
            {
                "title": "Explicit Column INSERT vs Positional INSERT",
                "scenario": "Specify column names explicitly in INSERT so future schema additions never break positional inserts.",
                "code": "INSERT INTO departments (id, name) VALUES (10, 'Cybersecurity');",
                "expected": "Inserts safely regardless of future nullable columns.",
            },
        ],
        step_by_step=[
            "1. List target columns explicitly in `INSERT INTO table (col1, col2)`.",
            "2. Test your `WHERE` filter with `SELECT` before executing `UPDATE` or `DELETE`.",
            "3. Prefer soft-delete flags (`is_deleted = 1`) for auditable user/account entities.",
        ],
        real_world="Account deletion and password reset updates use primary-key-scoped `UPDATE ... WHERE _id = ...` so one user's mutation never leaks across tenants.",
        common_mistakes=[
            "Running `UPDATE employees SET salary = 90000;` forgetting `WHERE id = ...`.",
            "Omitting column names in `INSERT INTO tbl VALUES (...)`, breaking after schema migrations.",
        ],
        exercises=[
            {"id": "sql-e3", "type": "conceptual", "prompt": "Why should you always run a SELECT with the exact WHERE clause before running DELETE in production?", "hint": "Verify row count matches intent before irreversible mutation."},
        ],
        quiz=[
            {"question": "What happens if you execute `DELETE FROM students;` without a WHERE clause?", "options": ["Deletes 1 row", "Fails with error", "Deletes ALL rows from students", "Drops the table schema"], "correctOptionIndex": 2, "explanation": "DELETE without WHERE removes every row while keeping the empty table schema."},
        ],
        summary="Always write explicit column lists on INSERT and test WHERE predicates before mutating data.",
        next_topic="sql-l4-functions",
        beginner_notes="Think twice before hitting run on UPDATE or DELETE: missing `WHERE` edits every row in the table!",
        intermediate_notes="Understand `ON CONFLICT` / `UPSERT` patterns and `RETURNING *` in PostgreSQL/SQLite.",
        advanced_notes="Delete vs Truncate logging overhead, foreign key cascade contention, and batch chunked deletes to avoid lock escalation.",
        starter_sql="SELECT id, name, salary FROM employees WHERE role = 'QA Engineer';",
    ),
    _sql_lesson(
        topic_id="sql-l4-functions",
        title="SQL Level 4: Aggregate, String, Date, Numeric & CASE Functions",
        level_num=4,
        level_name="SQL Functions",
        what_you_learn=[
            "Aggregating metrics with COUNT, SUM, AVG, MIN, and MAX",
            "Transforming text, numbers, and dates cleanly (`UPPER`, `COALESCE`, `ROUND`)",
            "Implementing conditional bucketing using `CASE WHEN ... THEN ... ELSE ... END`",
        ],
        prerequisites=["sql-l2-basic-queries"],
        simple_intro="Scalar functions transform each row individually; aggregate functions collapse multiple rows into a summary metric.",
        detailed_explanation=(
            "`COUNT(*)` counts all rows including NULLs, whereas `COUNT(column)` skips NULL values! "
            "`COALESCE(a, b)` returns the first non-null value, and `CASE WHEN` lets you categorize rows dynamically inside SELECT or aggregations."
        ),
        how_it_works="Aggregate functions accumulate state per group (or whole table if ungrouped) in O(N) scan or directly from covering indexes.",
        syntax=(
            "SELECT\n"
            "  COUNT(*) AS total_students,\n"
            "  COUNT(email) AS students_with_email,\n"
            "  ROUND(AVG(gpa), 2) AS avg_gpa,\n"
            "  SUM(CASE WHEN gpa >= 8.5 THEN 1 ELSE 0 END) AS distinction_count\n"
            "FROM students;"
        ),
        examples=[
            {
                "title": "Classifying Students with CASE & Aggregating",
                "scenario": "Count distinctions vs standard GPAs alongside average GPA in one pass.",
                "code": "SELECT COUNT(*) AS total, COUNT(email) AS with_email, ROUND(AVG(gpa), 2) AS avg_gpa, SUM(CASE WHEN gpa >= 8.5 THEN 1 ELSE 0 END) AS distinction FROM students;",
                "expected": "Single summary row with exact non-null email count and GPA breakdown.",
            },
            {
                "title": "Safe Fallback with COALESCE & String Formatting",
                "scenario": "Display `'Not Provided'` instead of NULL emails cleanly.",
                "code": "SELECT UPPER(name) AS student_name, COALESCE(email, 'Not Provided') AS contact FROM students;",
                "expected": "Clean uppercase names with readable contact fallback.",
            },
        ],
        step_by_step=[
            "1. Use `COUNT(*)` for row counts and `COUNT(col)` to ignore NULLs.",
            "2. Wrap `CASE WHEN` inside `SUM(...)` for multi-bucket pivot counts.",
            "3. Guard missing values using `COALESCE(col, fallback)`.",
        ],
        real_world="Placement dashboards use conditional aggregation (`SUM(CASE WHEN placed = 1 THEN 1 ELSE 0 END)`) to compute placement rate per branch in one query.",
        common_mistakes=[
            "Assuming `AVG(score)` includes NULL rows as zero (`AVG` ignores NULLs completely; use `AVG(COALESCE(score, 0))` if NULL means 0!).",
        ],
        exercises=[
            {"id": "sql-e4", "type": "sql", "prompt": "Write a query returning `MIN(salary)`, `MAX(salary)`, and `ROUND(AVG(salary), 2)` from `employees`.", "hint": "SELECT MIN(salary), MAX(salary), ROUND(AVG(salary), 2) FROM employees;"},
        ],
        quiz=[
            {"question": "What is the key difference between `COUNT(*)` and `COUNT(email)`?", "options": ["COUNT(*) is slower only", "COUNT(*) counts NULL rows while COUNT(email) ignores NULL emails", "Both ignore NULLs", "COUNT(email) sums text length"], "correctOptionIndex": 1, "explanation": "Column-specific COUNT(col) skips NULL values, whereas COUNT(*) counts every row."},
        ],
        summary="Combine `COUNT`, `SUM`, `AVG`, `COALESCE`, and `CASE WHEN` to turn raw tables into reliable analytical summaries.",
        next_topic="sql-l5-joins",
        beginner_notes="Think of `CASE WHEN` like an `if / elif / else` inside a SQL column.",
        intermediate_notes="`SUM(CASE WHEN ... THEN 1 ELSE 0 END)` lets you compute multiple filtered metrics in a single table pass.",
        advanced_notes="Avoid `COUNT(DISTINCT x)` over huge unindexed sets unless necessary; be mindful of integer division (`5 / 2 = 2` vs `5.0 / 2 = 2.5`) across dialects.",
        starter_sql="SELECT COUNT(*) AS total, COUNT(email) AS with_email, ROUND(AVG(gpa), 2) AS avg_gpa FROM students;",
    ),
    _sql_lesson(
        topic_id="sql-l5-joins",
        title="SQL Level 5: Mastering Joins (INNER, LEFT, RIGHT, FULL, CROSS & Self Joins)",
        level_num=5,
        level_name="Joins",
        what_you_learn=[
            "Combining normalized tables with INNER, LEFT, RIGHT, FULL OUTER, and CROSS JOIN",
            "Writing self-joins for hierarchical manager/employee or prerequisite data",
            "Avoiding silent LEFT JOIN destruction caused by filtering right-table columns in WHERE",
        ],
        prerequisites=["sql-l1-fundamentals", "sql-l4-functions"],
        simple_intro="Joins stitch related tables back together dynamically based on matching keys (such as `students.dept_id = departments.id`).",
        detailed_explanation=(
            "`INNER JOIN` returns only matching pairs. `LEFT JOIN` preserves ALL left-table rows (putting NULLs for unmatched right rows). "
            "Crucial trap: putting `right_table.col = 'X'` inside `WHERE` after a `LEFT JOIN` converts it back into an `INNER JOIN`! "
            "Right-table optional filters must go inside `ON ... AND right_table.col = 'X'`."
        ),
        how_it_works="Query planners execute joins via Nested Loop (indexed small inner lookup), Hash Join (in-memory hash table on equality keys), or Sort-Merge Join.",
        syntax=(
            "SELECT s.name AS student, d.name AS department, e.course_code\n"
            "FROM students s\n"
            "INNER JOIN departments d ON s.dept_id = d.id\n"
            "LEFT JOIN enrollments e ON s.id = e.student_id;"
        ),
        examples=[
            {
                "title": "Students with Department + Optional Enrollments",
                "scenario": "Keep even students who have zero course enrollments using LEFT JOIN.",
                "code": "SELECT s.name AS student, d.name AS department, e.course_code FROM students s INNER JOIN departments d ON s.dept_id = d.id LEFT JOIN enrollments e ON s.id = e.student_id ORDER BY s.id;",
                "expected": "All students appear; unenrolled students show NULL `course_code`.",
            },
            {
                "title": "Self Join: Employees and Their Managers",
                "scenario": "Join `employees` to itself to resolve `manager_id` names.",
                "code": "SELECT emp.name AS employee, COALESCE(mgr.name, 'CEO / Top') AS manager FROM employees emp LEFT JOIN employees mgr ON emp.manager_id = mgr.id;",
                "expected": "Lists each employee paired with their manager's name.",
            },
        ],
        step_by_step=[
            "1. Pick anchor table (`FROM students s`) preserving rows you never want to drop.",
            "2. Use `INNER JOIN` when matches are mandatory, `LEFT JOIN` when optional.",
            "3. Alias every table cleanly (`s`, `d`, `e`) and qualify ambiguous column names (`s.name`).",
        ],
        real_world="InterviewPilot joins `users` -> `submissions` -> `problems` to calculate accepted problems per topic per student.",
        common_mistakes=[
            "Filtering right-side columns of a `LEFT JOIN` inside `WHERE` instead of `ON`, accidentally turning it into an `INNER JOIN`.",
            "Forgetting a join condition (`ON`), triggering a Cartesian `CROSS JOIN` explosion.",
        ],
        exercises=[
            {"id": "sql-e5", "type": "sql", "prompt": "Write a LEFT JOIN between `students` and `enrollments` to find students with zero enrollments (`e.course_code IS NULL`).", "hint": "SELECT s.name FROM students s LEFT JOIN enrollments e ON s.id = e.student_id WHERE e.course_code IS NULL;"},
        ],
        quiz=[
            {"question": "Which join keeps ALL rows from the left table even when no matching row exists in the right table?", "options": ["INNER JOIN", "LEFT JOIN", "CROSS JOIN", "SELF JOIN only"], "correctOptionIndex": 1, "explanation": "LEFT OUTER JOIN retains unmatched left rows with NULLs on right-side columns."},
            {"question": "What happens if you run `SELECT * FROM A LEFT JOIN B ON A.id = B.a_id WHERE B.status = 'active'`?", "options": ["Retains NULL B rows", "Effectively converts to INNER JOIN by discarding NULL B.status rows", "SyntaxError", "Doubles rows"], "correctOptionIndex": 1, "explanation": "Unmatched rows have B.status = NULL, which fails `= 'active'` in WHERE."},
        ],
        summary="Choose INNER vs LEFT deliberately, place optional right-table predicates inside `ON`, and use self-joins for parent-child trees.",
        next_topic="sql-l6-intermediate-advanced",
        beginner_notes="INNER JOIN = intersection (only matches); LEFT JOIN = everything on the left + matching extras on the right.",
        intermediate_notes="Multiple joins + anti-join pattern (`LEFT JOIN ... WHERE right.id IS NULL`) outperforms `NOT IN` when NULLs exist.",
        advanced_notes="Nested Loop vs Hash Join vs Merge Join costs; `NOT IN (subquery with NULL)` returns 0 rows whereas `NOT EXISTS` handles NULLs safely.",
        starter_sql="SELECT s.name AS student, d.name AS department, e.course_code FROM students s INNER JOIN departments d ON s.dept_id = d.id LEFT JOIN enrollments e ON s.id = e.student_id;",
    ),
    _sql_lesson(
        topic_id="sql-l6-intermediate-advanced",
        title="SQL Level 6: GROUP BY, HAVING, Subqueries, CTEs & Window Functions",
        level_num=6,
        level_name="Intermediate & Advanced SQL",
        what_you_learn=[
            "Grouping rows (`GROUP BY`) and filtering aggregated groups (`HAVING` vs `WHERE`)",
            "Writing readable Common Table Expressions (CTEs / `WITH`) and subqueries",
            "Ranking and comparing peer rows without collapsing them using `ROW_NUMBER`, `RANK`, `DENSE_RANK`, `LEAD`, and `LAG`",
        ],
        prerequisites=["sql-l4-functions", "sql-l5-joins"],
        simple_intro="GROUP BY collapses rows into per-group summaries; Window Functions (`OVER (...)`) compute rankings and running totals while keeping every individual row intact.",
        detailed_explanation=(
            "`WHERE` filters individual rows BEFORE grouping; `HAVING` filters groups AFTER aggregation. "
            "CTEs (`WITH cte AS (...)`) replace deeply nested subqueries with clean top-to-bottom pipelines. "
            "Window functions (`RANK() OVER (PARTITION BY dept_id ORDER BY gpa DESC)`) never reduce row count — `ROW_NUMBER` assigns 1,2,3, `RANK` skips ties (1,1,3), `DENSE_RANK` does not skip (1,1,2)."
        ),
        how_it_works="Window engines partition input tuples by `PARTITION BY`, sort within each partition by `ORDER BY`, and sweep a frame (`ROWS BETWEEN ...`) in O(N log N).",
        syntax=(
            "WITH Ranked AS (\n"
            "  SELECT name, dept_id, gpa,\n"
            "         DENSE_RANK() OVER (PARTITION BY dept_id ORDER BY gpa DESC) AS dept_rank\n"
            "  FROM students\n"
            ")\n"
            "SELECT * FROM Ranked WHERE dept_rank <= 2;"
        ),
        examples=[
            {
                "title": "Top 2 Students Per Department Using CTE + DENSE_RANK",
                "scenario": "Find the top GPA students inside each department without collapsing names.",
                "code": "WITH Ranked AS (SELECT s.name, d.name AS dept, s.gpa, DENSE_RANK() OVER (PARTITION BY s.dept_id ORDER BY s.gpa DESC) AS rnk FROM students s JOIN departments d ON s.dept_id = d.id) SELECT * FROM Ranked WHERE rnk <= 2;",
                "expected": "Per-department top scorers cleanly ranked.",
            },
            {
                "title": "GROUP BY + HAVING Department Benchmark",
                "scenario": "List departments having average GPA above 8.0 and at least 2 students.",
                "code": "SELECT d.name, COUNT(*) AS headcount, ROUND(AVG(s.gpa), 2) AS avg_gpa FROM students s JOIN departments d ON s.dept_id = d.id GROUP BY d.name HAVING COUNT(*) >= 1 AND AVG(s.gpa) > 8.0;",
                "expected": "Only qualifying department aggregates returned.",
            },
        ],
        step_by_step=[
            "1. Filter raw rows with `WHERE` before `GROUP BY` for performance.",
            "2. Filter aggregate outputs with `HAVING`.",
            "3. Wrap `ROW_NUMBER` / `DENSE_RANK` inside a CTE before filtering `WHERE rnk <= N`.",
        ],
        real_world="Nth highest salary per department, retention cohorts, and daily running revenue charts rely directly on `DENSE_RANK`, `LAG`, and CTEs.",
        common_mistakes=[
            "Putting non-aggregated columns in SELECT that are absent from `GROUP BY`.",
            "Filtering a window alias directly inside `WHERE` of the same SELECT (must wrap in a CTE or subquery!).",
        ],
        exercises=[
            {"id": "sql-e6", "type": "sql", "prompt": "Find the 2nd highest salary employee using a CTE + `DENSE_RANK() OVER (ORDER BY salary DESC)`.", "hint": "WITH R AS (SELECT name, salary, DENSE_RANK() OVER (ORDER BY salary DESC) AS dr FROM employees) SELECT name, salary FROM R WHERE dr = 2;"},
        ],
        quiz=[
            {"question": "Given salaries [100, 100, 90], what rank does `DENSE_RANK()` assign to 90 vs `RANK()`?", "options": ["DENSE_RANK=2, RANK=3", "DENSE_RANK=3, RANK=2", "Both assign 2", "Both assign 3"], "correctOptionIndex": 0, "explanation": "RANK skips 2 after a two-way tie for 1st; DENSE_RANK continues sequentially at 2."},
            {"question": "When does `HAVING` execute relative to `WHERE` and `GROUP BY`?", "options": ["Before WHERE", "After GROUP BY", "Before FROM", "Only with UNION"], "correctOptionIndex": 1, "explanation": "WHERE filters rows before GROUP BY; HAVING filters aggregated groups afterward."},
        ],
        summary="Use CTEs for readability, HAVING for group filters, and Window Functions (`DENSE_RANK`, `LEAD`, `LAG`) for top-K per group interview problems.",
        next_topic="sql-l7-design",
        beginner_notes="GROUP BY gives 1 row per group; Window Functions give every row its group's rank or average beside it!",
        intermediate_notes="Recursive CTEs (`WITH RECURSIVE`) traverse org-charts (`manager_id`) or dependency trees.",
        advanced_notes="Correlated subqueries can run O(N^2) if not unnested by the optimizer; window frames default to `RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW` when `ORDER BY` is present.",
        starter_sql="SELECT name, role, salary, DENSE_RANK() OVER (ORDER BY salary DESC) AS salary_rank FROM employees;",
    ),
    _sql_lesson(
        topic_id="sql-l7-design",
        title="SQL Level 7: Database Design, Normalization (1NF–3NF), Indexes, Views & Triggers",
        level_num=7,
        level_name="Database Design",
        what_you_learn=[
            "Designing anomaly-free schemas using 1NF, 2NF, and 3NF",
            "How B-Tree indexes, composite indexes, Views, Procedures, and Triggers work",
            "When controlled denormalization helps read-heavy analytics",
        ],
        prerequisites=["sql-l5-joins", "sql-l6-intermediate-advanced"],
        simple_intro="Normalization prevents update anomalies by eliminating duplicate attributes; Indexes speed up reads using B-Tree lookup maps.",
        detailed_explanation=(
            "1NF ensures atomic column values (no nested lists); 2NF removes partial dependencies on part of a composite key; "
            "3NF removes transitive dependencies (non-key -> non-key). "
            "Views save reusable virtual queries; Indexes accelerate `WHERE`/`JOIN` predicates at the cost of extra write maintenance."
        ),
        how_it_works="A B-Tree index stores sorted key pointers (`O(log N)` traversal) using leftmost prefix order for composite indexes `(a, b)`.",
        syntax=(
            "CREATE INDEX idx_students_dept_gpa ON students(dept_id, gpa);\n\n"
            "CREATE VIEW top_candidates AS\n"
            "SELECT id, name, gpa FROM students WHERE gpa >= 8.5;"
        ),
        examples=[
            {
                "title": "Leftmost Prefix Index Selection",
                "scenario": "An index on `(dept_id, gpa)` speeds up `WHERE dept_id = 1 AND gpa > 8` AND `WHERE dept_id = 1`, NOT `WHERE gpa > 8` alone.",
                "code": "EXPLAIN QUERY PLAN SELECT name, gpa FROM students WHERE dept_id = 1 AND gpa >= 8.5;",
                "expected": "Shows whether query uses index vs full table scan.",
            },
            {
                "title": "3NF Split Example (Student -> Department)",
                "scenario": "Keep `dept_head` in `departments` rather than repeating it on every `students` row.",
                "code": "SELECT s.name, d.name AS department FROM students s JOIN departments d ON s.dept_id = d.id;",
                "expected": "Changing a department name edits 1 row instead of 10,000.",
            },
        ],
        step_by_step=[
            "1. Eliminate multi-value columns (1NF).",
            "2. Ensure every non-key attribute depends on the WHOLE key (2NF) and NOTHING BUT the key (3NF).",
            "3. Index high-selectivity `WHERE`, `JOIN`, and `ORDER BY` keys; benchmark write cost.",
        ],
        real_world="E-commerce orders copy the `unit_price_at_purchase` onto `order_items` (intentional denormalization) so future catalog price updates don't corrupt past invoices.",
        common_mistakes=[
            "Indexing every column blindly (slows INSERT/UPDATE/DELETE and bloats RAM).",
            "Expecting composite index `(a, b)` to optimize queries filtering strictly on `b`.",
        ],
        exercises=[
            {"id": "sql-e7", "type": "sql", "prompt": "Run `EXPLAIN QUERY PLAN SELECT * FROM students WHERE gpa >= 8.5;` to inspect how SQLite plans the scan.", "hint": "Prefix any SELECT with EXPLAIN QUERY PLAN."},
        ],
        quiz=[
            {"question": "Which normal form eliminates transitive dependencies between two non-key columns?", "options": ["1NF", "2NF", "3NF", "UNF"], "correctOptionIndex": 2, "explanation": "3NF guarantees non-key columns depend only on the candidate key, not another non-key attribute."},
        ],
        summary="Normalize to 3NF to protect data integrity, add targeted B-Tree indexes along query patterns, and wrap complex joins in Views.",
        next_topic="sql-l8-performance-transactions",
        beginner_notes="Normalization = don't store the same fact twice. Index = back-of-the-book alphabetical pointer so you don't read every page.",
        intermediate_notes="Covering indexes include all queried columns so the engine skips heap/table random I/O entirely (`Index-Only Scan`).",
        advanced_notes="BCNF vs 3NF, B+Tree page split fill-factor, materialized views vs logical views, and trigger recursion pitfalls.",
        starter_sql="EXPLAIN QUERY PLAN SELECT name, gpa FROM students WHERE gpa >= 8.5;",
    ),
    _sql_lesson(
        topic_id="sql-l8-performance-transactions",
        title="SQL Level 8: ACID Transactions, Isolation Levels, Deadlocks & Query Plans",
        level_num=8,
        level_name="Performance & Transactions",
        what_you_learn=[
            "ACID guarantees (Atomicity, Consistency, Isolation, Durability)",
            "COMMIT, ROLLBACK, isolation anomalies (Dirty/Non-Repeatable/Phantom Reads)",
            "Preventing deadlocks and reading EXPLAIN query plans",
        ],
        prerequisites=["sql-l7-design"],
        simple_intro="A transaction groups multiple SQL statements into an all-or-nothing unit so crashes or failures never leave balances or records half-updated.",
        detailed_explanation=(
            "Transactions use Write-Ahead Logging (WAL) and Multi-Version Concurrency Control (MVCC). "
            "Higher isolation levels (`READ COMMITTED` -> `REPEATABLE READ` -> `SERIALIZABLE`) prevent more concurrency anomalies at the cost of lock/retry overhead. "
            "Deadlocks happen when Tx1 holds A waiting for B while Tx2 holds B waiting for A — fix by enforcing consistent lock acquisition ordering."
        ),
        how_it_works="Engines log changes sequentially to durable WAL segments before returning COMMIT success, allowing instant ROLLBACK of partial work.",
        syntax=(
            "BEGIN TRANSACTION;\n"
            "  UPDATE accounts SET balance = balance - 500 WHERE id = 1;\n"
            "  UPDATE accounts SET balance = balance + 500 WHERE id = 2;\n"
            "COMMIT;"
        ),
        examples=[
            {
                "title": "Inspecting Join Execution Strategy",
                "scenario": "Compare scan cost using EXPLAIN QUERY PLAN across indexed foreign keys.",
                "code": "EXPLAIN QUERY PLAN SELECT s.name, d.name FROM students s JOIN departments d ON s.dept_id = d.id;",
                "expected": "Displays SEARCH/SCAN order selected by optimizer.",
            },
            {
                "title": "Deadlock Avoidance Ordering Rule",
                "scenario": "Always lock/update lower `id` row before higher `id` row across concurrent transfers.",
                "code": "-- Always lock min(a,b) then max(a,b) to break circular wait",
                "expected": "Guarantees zero circular lock cycles.",
            },
        ],
        step_by_step=[
            "1. Keep transactions short; never hold DB transactions open across external HTTP calls.",
            "2. Order multi-row locks consistently to prevent deadlocks.",
            "3. Inspect `EXPLAIN` / `EXPLAIN ANALYZE` on slow queries to spot sequential scans.",
        ],
        real_world="Atomic `find_one_and_update` / SQL `UPDATE ... WHERE expires > now` ensures single-use password reset tokens cannot be redeemed concurrently twice.",
        common_mistakes=[
            "Performing external LLM or payment network calls inside an open SQL transaction.",
            "Assuming `READ COMMITTED` prevents lost updates on `SELECT balance` followed by `UPDATE balance = old - X` without `FOR UPDATE` / atomic increment.",
        ],
        exercises=[
            {"id": "sql-e8", "type": "conceptual", "prompt": "Why does `UPDATE accounts SET balance = balance - 100 WHERE id = 1 AND balance >= 100` beat reading balance in Python then writing balance = new_val?", "hint": "Prevents race-condition lost updates under concurrent requests."},
        ],
        quiz=[
            {"question": "Which ACID property guarantees committed transactions survive a sudden power outage?", "options": ["Atomicity", "Consistency", "Isolation", "Durability"], "correctOptionIndex": 3, "explanation": "Durability ensures committed data is persisted (typically via WAL) across crashes."},
            {"question": "How do you prevent circular deadlocks when transferring balances between two accounts?", "options": ["Disable indexes", "Always acquire row locks in deterministic ID order", "Use SELECT *", "Remove foreign keys"], "correctOptionIndex": 1, "explanation": "Consistent lock ordering breaks Coffman's circular-wait condition."},
        ],
        summary="Protect invariants with atomic transactions, deterministic lock ordering, and EXPLAIN-verified indexed plans.",
        next_topic="sql-l9-advanced-architecture",
        beginner_notes="Atomicity = all or nothing (bank transfer debit + credit both succeed or both undo).",
        intermediate_notes="Understand PostgreSQL `READ COMMITTED` default vs MySQL InnoDB `REPEATABLE READ` gap locking.",
        advanced_notes="MVCC tuple bloat/vacuuming, Optimistic Concurrency Control (`WHERE version = old_ver`), and Serializable Snapshot Isolation (SSI).",
        starter_sql="EXPLAIN QUERY PLAN SELECT s.name, d.name FROM students s JOIN departments d ON s.dept_id = d.id;",
    ),
    _sql_lesson(
        topic_id="sql-l9-advanced-architecture",
        title="SQL Level 9: Database Security, Partitioning, Backups & Architecture",
        level_num=9,
        level_name="Advanced Concepts",
        what_you_learn=[
            "Preventing SQL Injection strictly with parameterized queries",
            "Least-privilege roles/permissions, horizontal partitioning/sharding concepts",
            "Point-in-time recovery (PITR), backups, and read replicas",
        ],
        prerequisites=["sql-l8-performance-transactions"],
        simple_intro="Production SQL architecture combines strict security (parameterization + least-privilege roles), partition scalability, and tested recovery backups.",
        detailed_explanation=(
            "String-concatenating user input into SQL (`f'WHERE name = {q}'`) enables SQL Injection regardless of client validation — always pass bind parameters (`?` / `$1`). "
            "For billion-row tables, range/hash partitioning splits indexes into smaller hot segments, while WAL archiving enables Point-In-Time Recovery."
        ),
        how_it_works="Parameterized queries separate SQL syntax parsing (AST) from user values strictly at the driver protocol layer.",
        syntax=(
            "-- Parameterized query (safe):\n"
            "SELECT id, name FROM students WHERE email = ?;\n\n"
            "-- Least privilege role:\n"
            "GRANT SELECT, INSERT, UPDATE ON students TO app_service_role;"
        ),
        examples=[
            {
                "title": "Safe Parameterization vs Vulnerable String Format",
                "scenario": "Never interpolate raw strings; bind user input as parameters.",
                "code": "-- Safe driver call: cursor.execute('SELECT * FROM students WHERE id = ?', (student_id,))\nSELECT id, name, gpa FROM students WHERE id = 1;",
                "expected": "Input `'1 OR 1=1'` is treated strictly as literal data, never SQL code.",
            },
            {
                "title": "Designing Partition Key on High-Volume Audit Logs",
                "scenario": "Range partition audit tables by month (`created_at`) for fast retention drops (`DROP PARTITION`).",
                "code": "SELECT order_id, status, amount, created_at FROM orders ORDER BY created_at DESC;",
                "expected": "Recent queries prune old historical partitions cleanly.",
            },
        ],
        step_by_step=[
            "1. Enforce parameterized queries everywhere; never build SQL strings with user text.",
            "2. Grant app users CRUD privileges only (`no DROP/SUPERUSER`).",
            "3. Automate WAL + snapshot backups and periodically test restoring onto an isolated instance.",
        ],
        real_world="SaaS analytics scale reads via async read replicas while routing mutations strictly to the primary writer.",
        common_mistakes=[
            "Testing backups by only checking cron logs without actually verifying a restore.",
            "Using DB admin credentials for the web application runtime.",
        ],
        exercises=[
            {"id": "sql-e9", "type": "conceptual", "prompt": "Explain why parameterized queries prevent SQL Injection even without stripping single quotes.", "hint": "Driver sends SQL template and literal parameter values separately."},
        ],
        quiz=[
            {"question": "What is the single strongest defense against SQL Injection?", "options": ["Client-side regex", "Parameterized queries / prepared statements", "Hiding table names", "Base64 encoding"], "correctOptionIndex": 1, "explanation": "Prepared statements bind inputs strictly as values, never executable syntax."},
        ],
        summary="Parameterize every query, minimize DB role privileges, partition time-series logs cleanly, and test backup restores.",
        next_topic="sql-l10-projects-interviews",
        beginner_notes="Always use `?` placeholders instead of string `+` when putting user input into SQL.",
        intermediate_notes="Understand horizontal read replicas, replication lag (`read-your-own-writes`), and connection pooling (PgBouncer).",
        advanced_notes="Range vs Hash partitioning, sharding tradeoffs (cross-shard joins), and logical vs physical streaming replication.",
        starter_sql="SELECT order_id, student_id, amount, status, created_at FROM orders ORDER BY created_at DESC;",
    ),
    _sql_lesson(
        topic_id="sql-l10-projects-interviews",
        title="SQL Level 10: Real-World Schemas, Business Reporting & Interview Challenges",
        level_num=10,
        level_name="Projects & Interview Preparation",
        what_you_learn=[
            "Modeling Student, Employee, E-Commerce, and Library schemas cleanly",
            "Solving multi-join + window + retention interview queries step by step",
            "Communicating schema & query optimization tradeoffs in interviews",
        ],
        prerequisites=["sql-l6-intermediate-advanced", "sql-l7-design", "sql-l8-performance-transactions"],
        simple_intro="Level 10 puts everything together across real schemas (Students, Employees, Orders) and top placement SQL interview questions.",
        detailed_explanation=(
            "Interview SQL rounds rarely test syntax trivia alone — they test multi-step analytical queries: revenue per customer with running totals, "
            "finding gaps/consecutive streaks, detecting orphaned rows via anti-joins, and optimizing slow reports with composite indexes."
        ),
        how_it_works="Decompose complex business prompts into modular CTE steps: (1) Clean/filter base tables -> (2) Aggregate/join -> (3) Rank/window -> (4) Final projection.",
        syntax=(
            "WITH CustomerSpend AS (\n"
            "  SELECT s.id, s.name, COALESCE(SUM(o.amount), 0) AS total_spent,\n"
            "         COUNT(o.order_id) AS order_count\n"
            "  FROM students s\n"
            "  LEFT JOIN orders o ON s.id = o.student_id AND o.status = 'paid'\n"
            "  GROUP BY s.id, s.name\n"
            ")\n"
            "SELECT *, DENSE_RANK() OVER (ORDER BY total_spent DESC) AS spend_rank\n"
            "FROM CustomerSpend;"
        ),
        examples=[
            {
                "title": "E-Commerce Paid Revenue & Customer Rank (Project Query)",
                "scenario": "Include all students even with $0 paid orders, summing paid orders and ranking spenders.",
                "code": "WITH Spend AS (SELECT s.id, s.name, COALESCE(SUM(o.amount), 0) AS paid_total, COUNT(o.order_id) AS orders_cnt FROM students s LEFT JOIN orders o ON s.id = o.student_id AND o.status = 'paid' GROUP BY s.id, s.name) SELECT *, DENSE_RANK() OVER (ORDER BY paid_total DESC) AS rnk FROM Spend;",
                "expected": "Accurate per-user spend keeping $0 buyers cleanly via `o.status = 'paid'` inside ON.",
            },
            {
                "title": "Top Earner Per Role Without Self-Correlation O(N^2)",
                "scenario": "Select highest paid employee in each role cleanly via window function.",
                "code": "WITH RoleRank AS (SELECT name, role, salary, DENSE_RANK() OVER (PARTITION BY role ORDER BY salary DESC) AS dr FROM employees) SELECT name, role, salary FROM RoleRank WHERE dr = 1 ORDER BY salary DESC;",
                "expected": "Returns each role's highest earner (preserving ties accurately).",
            },
        ],
        step_by_step=[
            "1. Clarify edge cases aloud: ties (`RANK` vs `DENSE_RANK`), zero-activity entities (`LEFT JOIN`), NULLs.",
            "2. Build intermediate CTEs and verify each step logically.",
            "3. State time/index complexity (`O(N log N)` sort or index scan).",
        ],
        real_world="Capstone project challenge: extend Student/Course/Order queries to produce monthly cohort retention and top-3 course enrollments.",
        common_mistakes=[
            "Using `LIMIT 1` for 'highest per group' instead of `DENSE_RANK() = 1` (breaks ties and cannot partition per group cleanly).",
        ],
        exercises=[
            {"id": "sql-e10", "type": "sql", "prompt": "Challenge: Compute total paid revenue per course status and find each role's top earner in `employees`.", "hint": "Use WITH RoleRank AS (SELECT name, role, salary, DENSE_RANK() OVER (PARTITION BY role ORDER BY salary DESC) AS dr FROM employees) SELECT * FROM RoleRank WHERE dr = 1;"},
        ],
        quiz=[
            {"question": "You want every customer's total PAID orders (showing 0 for customers with only cancelled orders). Where must `status = 'paid'` go?", "options": ["In WHERE", "Inside the LEFT JOIN ON condition", "Inside HAVING", "Inside ORDER BY"], "correctOptionIndex": 1, "explanation": "Putting `o.status = 'paid'` inside ON filters orders before joining without dropping unmatched customers."},
        ],
        summary="You completed the 10-Level SQL Mastery roadmap! Practice writing multi-CTE queries in the SQL Playground and test yourself in Assessments.",
        next_topic="db-indexing",
        beginner_notes="Break every scary interview prompt into 2–3 small CTEs (`WITH step1 AS (...), step2 AS (...)`).",
        intermediate_notes="Always check for ties, NULLs in aggregates, and `LEFT JOIN ... ON` filtering nuances.",
        advanced_notes="Explain covering indexes, hash vs merge joins, and partition pruning tradeoffs as part of your final answer.",
        starter_sql="WITH Spend AS (SELECT s.id, s.name, COALESCE(SUM(o.amount), 0) AS paid_total FROM students s LEFT JOIN orders o ON s.id = o.student_id AND o.status = 'paid' GROUP BY s.id, s.name) SELECT *, DENSE_RANK() OVER (ORDER BY paid_total DESC) AS rnk FROM Spend;",
    ),
]


# ---------------------------------------------------------------------------
# Full 7-Domain Architecture (Honest Course Completeness Status)
# ---------------------------------------------------------------------------
FULL_DOMAIN_ARCHITECTURE: List[Dict[str, Any]] = [
    {
        "domainId": "programming",
        "title": "Programming Languages",
        "description": "Core language runtimes, memory models, and idioms (SQL is covered in depth under Databases).",
        "courses": [
            {
                "courseId": "prog-python",
                "title": "Python Core & Backend Concurrency",
                "status": "CURATED_STARTER",
                "statusLabel": "Core Topics Available",
                "level": "Beginner to Intermediate",
                "estimatedHours": 4,
                "summary": "Python generators, GIL behavior, memory counting, and asyncio event loops.",
                "modules": [
                    {"moduleId": "py-mod-1", "title": "Core Runtime & Async Patterns", "topics": ["python-programming", "python-internals"]},
                ],
            },
            {
                "courseId": "prog-java-js",
                "title": "Java JVM & Modern JavaScript",
                "status": "CURATED_STARTER",
                "statusLabel": "Core Topics Available",
                "level": "Intermediate",
                "estimatedHours": 4,
                "summary": "JVM Stack/Heap execution alongside V8 microtask queues and async primitives.",
                "modules": [
                    {"moduleId": "jvm-js-1", "title": "Language Internals", "topics": ["java-programming", "javascript-core"]},
                ],
            },
            {
                "courseId": "prog-c-cpp",
                "title": "C & C++ Systems Foundations",
                "status": "COMPLETE",
                "statusLabel": "Complete Course (3 Lessons)",
                "level": "Intermediate to Advanced",
                "estimatedHours": 5,
                "summary": "Pointers, stack vs heap RAII smart pointers, STL container complexity, move semantics, and deadlock-free concurrency.",
                "modules": [
                    {"moduleId": "cpp-mod-1", "title": "Memory, STL & Systems Concurrency", "topics": ["c-cpp-pointers-memory", "c-cpp-stl-containers", "c-cpp-concurrency-move"]},
                ],
            },
        ],
    },
    {
        "domainId": "cs-fundamentals",
        "title": "Computer Science Fundamentals",
        "description": "DSA, OS, DBMS, Computer Networks, OOP, COA, and System Design.",
        "courses": [
            {
                "courseId": "cs-dsa-complete",
                "title": "Data Structures & Algorithms",
                "status": "CURATED_STARTER",
                "statusLabel": "16 Core Lessons Available",
                "level": "Beginner to Advanced",
                "estimatedHours": 14,
                "summary": "Linear structures, trees, heaps, graphs, greedy proofs, backtracking, and dynamic programming.",
                "modules": [
                    {"moduleId": "cs-dsa-lin", "title": "Linear Structures", "topics": ["arrays", "strings", "linked-lists", "stack", "queue", "hashing"]},
                    {"moduleId": "cs-dsa-nonlin", "title": "Trees, Heaps & Graphs", "topics": ["recursion", "trees", "bst", "heaps", "graphs"]},
                    {"moduleId": "cs-dsa-algo", "title": "Algorithm Design", "topics": ["sorting", "binary-search", "greedy", "backtracking", "dynamic-programming"]},
                ],
            },
            {
                "courseId": "cs-sys-core",
                "title": "DBMS, System Design & Core CS",
                "status": "CURATED_STARTER",
                "statusLabel": "Core Modules Available",
                "level": "Intermediate",
                "estimatedHours": 5,
                "summary": "Relational normalization, B-Tree indexing, horizontal scaling, caching, and CAP theorem.",
                "modules": [
                    {"moduleId": "cs-sys-1", "title": "Storage & Distributed Architecture", "topics": ["sql-relations", "db-indexing", "system-design-intro"]},
                ],
            },
        ],
    },
    {
        "domainId": "web-development",
        "title": "Web Development",
        "description": "HTML, CSS, JavaScript, React, Node/FastAPI REST APIs, and Full Stack systems.",
        "courses": [
            {
                "courseId": "web-fullstack",
                "title": "React Frontend & REST API Engineering",
                "status": "CURATED_STARTER",
                "statusLabel": "Core Lessons Available",
                "level": "Intermediate",
                "estimatedHours": 6,
                "summary": "JavaScript event loop, React reconciliation & state, FastAPI Pydantic design, and database storage.",
                "modules": [
                    {"moduleId": "web-fe", "title": "Frontend & JavaScript", "topics": ["javascript-core", "react-architecture"]},
                    {"moduleId": "web-be", "title": "Backend APIs & Persistence", "topics": ["fastapi-backend-design", "sql-relations", "db-indexing"]},
                ],
            },
        ],
    },
    {
        "domainId": "databases",
        "title": "Databases",
        "description": "Complete SQL mastery, relational design, indexing, transactions, and NoSQL.",
        "courses": [
            {
                "courseId": "sql-complete",
                "title": "Complete SQL Mastery (Levels 1–10)",
                "status": "COMPLETE",
                "statusLabel": "Complete Course (10 Levels)",
                "level": "Beginner to Advanced",
                "estimatedHours": 12,
                "summary": "End-to-end relational SQL from tables & keys to joins, window functions, transactions, and reporting projects.",
                "modules": [
                    {"moduleId": "db-sql-1", "title": "Levels 1–4: Fundamentals, Queries, DML & Functions", "topics": ["sql-l1-fundamentals", "sql-l2-basic-queries", "sql-l3-dml", "sql-l4-functions"]},
                    {"moduleId": "db-sql-2", "title": "Levels 5–6: Joins, Grouping, CTEs & Window Functions", "topics": ["sql-l5-joins", "sql-l6-intermediate-advanced"]},
                    {"moduleId": "db-sql-3", "title": "Levels 7–10: Design, Transactions, Security & Projects", "topics": ["sql-l7-design", "sql-l8-performance-transactions", "sql-l9-advanced-architecture", "sql-l10-projects-interviews"]},
                ],
            },
            {
                "courseId": "db-nosql-idx",
                "title": "Indexing Internals & NoSQL Concepts",
                "status": "CURATED_STARTER",
                "statusLabel": "Core Topics Available",
                "level": "Intermediate",
                "estimatedHours": 3,
                "summary": "B-Trees vs LSM trees, composite index selectivity, and relational integrity.",
                "modules": [
                    {"moduleId": "db-idx-1", "title": "Storage & Indexing", "topics": ["db-indexing", "sql-relations"]},
                ],
            },
        ],
    },
    {
        "domainId": "artificial-intelligence",
        "title": "Artificial Intelligence",
        "description": "ML evaluation, Deep Learning attention, NLP, Generative AI, LLMs, and RAG.",
        "courses": [
            {
                "courseId": "ai-ml-genai-track",
                "title": "Machine Learning, Transformers & Grounded RAG",
                "status": "CURATED_STARTER",
                "statusLabel": "Starter Content",
                "level": "Intermediate to Advanced",
                "estimatedHours": 6,
                "summary": "Precision/Recall evaluation, Transformer scaled attention, and grounded RAG citation pipelines.",
                "modules": [
                    {"moduleId": "ai-m1", "title": "ML & Deep Learning Foundations", "topics": ["ml-foundations", "deep-learning-transformers"]},
                    {"moduleId": "ai-m2", "title": "Generative AI & RAG Systems", "topics": ["genai-rag-systems"]},
                ],
            },
            {
                "courseId": "ai-math-cv-agents",
                "title": "Math for AI, NLP, Computer Vision & AI Agents",
                "status": "COMPLETE",
                "statusLabel": "Complete Course (3 Lessons)",
                "level": "Intermediate to Advanced",
                "estimatedHours": 6,
                "summary": "Linear algebra, cosine similarity, subword tokenization, CNN vision layers, and bounded tool-calling AI agent loops.",
                "modules": [
                    {"moduleId": "ai-adv-1", "title": "AI Math, Vision/NLP & Agent Systems", "topics": ["ai-math-vectors-probability", "ai-nlp-computer-vision", "ai-agents-tool-use"]},
                ],
            },
        ],
    },
    {
        "domainId": "development-deployment",
        "title": "Development and Deployment",
        "description": "Git, Linux, Docker, Cloud basics, CI/CD, and scalable backend architecture.",
        "courses": [
            {
                "courseId": "devops-arch",
                "title": "Backend Architecture & Production Foundations",
                "status": "CURATED_STARTER",
                "statusLabel": "Starter Content",
                "level": "Intermediate",
                "estimatedHours": 3,
                "summary": "REST API validation, horizontal scaling, caching, and load balancing fundamentals.",
                "modules": [
                    {"moduleId": "dev-1", "title": "API & System Architecture", "topics": ["fastapi-backend-design", "system-design-intro"]},
                ],
            },
            {
                "courseId": "devops-containers-cicd",
                "title": "Git, Linux CLI, Docker & CI/CD Pipelines",
                "status": "COMPLETE",
                "statusLabel": "Complete Course (3 Lessons)",
                "level": "Beginner to Intermediate",
                "estimatedHours": 5,
                "summary": "Git branching/rebasing, POSIX permissions, port debugging, Dockerfile layer caching, and automated test-gated CI/CD.",
                "modules": [
                    {"moduleId": "dev-cicd-1", "title": "Version Control, Linux & Container Pipelines", "topics": ["devops-git-workflows", "devops-linux-cli", "devops-docker-cicd"]},
                ],
            },
        ],
    },
    {
        "domainId": "placement-preparation",
        "title": "Placement Preparation",
        "description": "Aptitude, logical reasoning, verbal ability, coding, and behavioral STAR interviews.",
        "courses": [
            {
                "courseId": "placement-interviews",
                "title": "Technical & Behavioral Interview Readiness",
                "status": "CURATED_STARTER",
                "statusLabel": "Core Topics + Linked Practice",
                "level": "Beginner to Advanced",
                "estimatedHours": 5,
                "summary": "Problem clarification frameworks, STAR storytelling, linked seamlessly to Coding Arena, Aptitude, and Assessments.",
                "modules": [
                    {"moduleId": "pl-1", "title": "Interview Delivery & Core Coding", "topics": ["interview-behavioral-star", "arrays", "system-design-intro"]},
                ],
            },
        ],
    },
]


def get_sql_lesson(topic_id: str) -> Optional[Dict[str, Any]]:
    for lesson in SQL_LESSONS:
        if lesson["topicId"] == topic_id:
            return dict(lesson)
    return None


_CONTENT_STATUS_BADGE = {
    "COMPLETE": "COMPLETE",
    "CURATED_STARTER": "STARTER CONTENT",
    "IN_AUTHORING": "IN PROGRESS",
    "NOT_AVAILABLE": "NOT AVAILABLE",
}

SQL_SANDBOX_SCHEMA = [
    {"table": "departments", "columns": ["id (PK)", "name"]},
    {"table": "students", "columns": ["id (PK)", "name", "dept_id (FK)", "gpa", "graduation_year", "email"]},
    {"table": "enrollments", "columns": ["id (PK)", "student_id (FK)", "course_code", "grade"]},
    {"table": "employees", "columns": ["id (PK)", "name", "role", "salary", "manager_id"]},
    {"table": "orders", "columns": ["order_id (PK)", "student_id", "amount", "status", "created_at"]},
]

SQL_DML_LESSONS = {"sql-l3-dml", "sql-l7-design", "sql-l8-performance-transactions"}


def _resolve_exercise_mode(topic_id: str) -> str:
    if topic_id.startswith("sql-l") or topic_id == "sql-relations":
        return "sql"
    if topic_id in ("javascript-core", "react-architecture"):
        return "web_preview"
    if topic_id in (
        "arrays", "strings", "linked-lists", "stack", "queue", "hashing",
        "recursion", "trees", "bst", "heaps", "graphs", "sorting",
        "binary-search", "greedy", "backtracking", "dynamic-programming",
        "python-programming", "python-internals", "java-programming",
        "c-cpp-pointers-memory", "c-cpp-stl-containers", "c-cpp-concurrency-move",
    ):
        return "coding_arena"
    return "conceptual_lab"


def get_course_context_for_topic(
    topic_id: str,
    topic_meta_map: Optional[Dict[str, Dict[str, Any]]] = None,
    completed_ids: Optional[set] = None,
) -> Optional[Dict[str, Any]]:
    """Return full course sidebar structure, prev/next lesson navigation, and interactive exercise mode."""
    done = completed_ids or set()
    sql_meta = {l["topicId"]: l for l in SQL_LESSONS}
    combined_meta = {**(topic_meta_map or {}), **sql_meta}

    for dom in FULL_DOMAIN_ARCHITECTURE:
        for course in dom.get("courses", []):
            flat_topics: List[Dict[str, Any]] = []
            modules_out: List[Dict[str, Any]] = []
            found_idx = -1
            for mod in course.get("modules", []):
                mod_items = []
                for tid in mod.get("topics", []):
                    meta = combined_meta.get(tid, {})
                    item = {
                        "topicId": tid,
                        "title": meta.get("title", tid.replace("-", " ").title()),
                        "difficulty": meta.get("difficulty", "Medium"),
                        "duration": meta.get("duration", "30 mins"),
                        "levelNumber": meta.get("levelNumber"),
                        "completed": tid in done,
                        "isCurrent": tid == topic_id,
                    }
                    if tid == topic_id:
                        found_idx = len(flat_topics)
                    flat_topics.append(item)
                    mod_items.append(item)
                modules_out.append({
                    "moduleId": mod["moduleId"],
                    "title": mod["title"],
                    "topics": mod_items,
                })
            if found_idx != -1:
                prev_topic = flat_topics[found_idx - 1] if found_idx > 0 else None
                next_topic = flat_topics[found_idx + 1] if found_idx + 1 < len(flat_topics) else None
                ex_mode = _resolve_exercise_mode(topic_id)
                return {
                    "domainId": dom["domainId"],
                    "domainTitle": dom["title"],
                    "courseId": course["courseId"],
                    "courseTitle": course["title"],
                    "contentStatus": _CONTENT_STATUS_BADGE.get(course["status"], "STARTER CONTENT"),
                    "modules": modules_out,
                    "completedTopics": sum(1 for t in flat_topics if t["completed"]),
                    "totalTopics": len(flat_topics),
                    "prevTopic": prev_topic,
                    "nextTopic": next_topic,
                    "exerciseMode": ex_mode,
                    "sqlSandboxMode": "dml" if topic_id in SQL_DML_LESSONS else "readonly",
                    "sqlSchema": SQL_SANDBOX_SCHEMA if ex_mode == "sql" else [],
                }
    return None


def get_full_domains_overview(
    topic_meta_map: Dict[str, Dict[str, Any]],
    completed_ids: Optional[set] = None,
    last_visited: Optional[Dict[str, Any]] = None,
    enrolled_courses: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Build Domain -> Course -> Level/Module -> Topic overview with honest completion status & real progress."""
    done = completed_ids or set()
    enrolled_set = set(enrolled_courses or [])
    sql_meta = {l["topicId"]: l for l in SQL_LESSONS}
    combined_meta = {**topic_meta_map, **sql_meta}

    domains_out: List[Dict[str, Any]] = []
    for dom in FULL_DOMAIN_ARCHITECTURE:
        courses_out: List[Dict[str, Any]] = []
        for course in dom.get("courses", []):
            modules_out: List[Dict[str, Any]] = []
            c_total = 0
            c_done = 0
            for mod in course.get("modules", []):
                mod_topics = []
                mod_done = 0
                for tid in mod.get("topics", []):
                    meta = combined_meta.get(tid, {})
                    is_done = tid in done
                    c_total += 1
                    if is_done:
                        c_done += 1
                        mod_done += 1
                    mod_topics.append({
                        "topicId": tid,
                        "title": meta.get("title", tid.replace("-", " ").title()),
                        "difficulty": meta.get("difficulty", "Medium"),
                        "duration": meta.get("duration", "30 mins"),
                        "levelNumber": meta.get("levelNumber"),
                        "levelName": meta.get("levelName"),
                        "completed": is_done,
                        "lessonUrl": f"/learning/{tid}",
                    })
                modules_out.append({
                    "moduleId": mod["moduleId"],
                    "title": mod["title"],
                    "topics": mod_topics,
                    "completedCount": mod_done,
                    "totalCount": len(mod_topics),
                })

            c_pct = round((c_done / c_total) * 100) if c_total > 0 else 0
            courses_out.append({
                "courseId": course["courseId"],
                "title": course["title"],
                "status": course["status"],
                "contentStatus": _CONTENT_STATUS_BADGE.get(course["status"], "STARTER CONTENT"),
                "statusLabel": course["statusLabel"],
                "level": course["level"],
                "estimatedHours": course["estimatedHours"],
                "summary": course["summary"],
                "modules": modules_out,
                "completedTopics": c_done,
                "totalTopics": c_total,
                "completionPercentage": c_pct,
                "enrolled": (course["courseId"] in enrolled_set) or (c_done > 0),
            })

        domains_out.append({
            "domainId": dom["domainId"],
            "title": dom["title"],
            "description": dom["description"],
            "courses": courses_out,
        })

    return {
        "hierarchy": ["Domain", "Course", "Level", "Module", "Topic", "Lesson", "Example", "Practice", "Quiz", "Assessment", "Project"],
        "domains": domains_out,
        "lastVisited": last_visited,
        "enrolledCourses": sorted(enrolled_set),
    }


# ---------------------------------------------------------------------------
# Isolated In-Memory SQLite Playground (Zero MongoDB / OS / File Access)
# C-level sqlite3.set_authorizer + set_progress_handler CPU step cap
# ---------------------------------------------------------------------------
_DISALLOWED_SQL_RE = re.compile(
    r"\b(ATTACH|DETACH|PRAGMA|VACUUM|LOAD_EXTENSION|RANDOMBLOB|ZEROBLOB)\b",
    re.IGNORECASE,
)


def execute_sandbox_sql(
    query: str,
    mode: str = "readonly",
    expected_sql: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Execute a student SQL query safely inside an isolated temporary in-memory SQLite instance.
    Defaults to strict read-only mode via SQLite C authorizer + VM opcode progress cap.
    Never touches MongoDB, the host filesystem, or production data.
    """
    clean_q = (query or "").strip()
    if not clean_q:
        raise ValueError("Please enter a SQL query to run.")
    if len(clean_q) > 1500:
        raise ValueError("Query exceeds maximum length of 1500 characters.")
    if mode not in ("readonly", "dml"):
        mode = "readonly"
    if _DISALLOWED_SQL_RE.search(clean_q):
        raise ValueError("Restricted SQL administrative keyword detected. Database configuration and external attachment are disabled.")

    t_start = time.perf_counter()
    conn = sqlite3.connect(":memory:", timeout=2.0)
    try:
        cur = conn.cursor()
        # Seed safe synthetic placement tables before attaching authorizer
        cur.executescript(
            """
            CREATE TABLE departments (id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE);
            CREATE TABLE students (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                dept_id INTEGER,
                gpa REAL,
                graduation_year INTEGER,
                email TEXT,
                FOREIGN KEY (dept_id) REFERENCES departments(id)
            );
            CREATE TABLE enrollments (
                id INTEGER PRIMARY KEY,
                student_id INTEGER,
                course_code TEXT NOT NULL,
                grade TEXT,
                FOREIGN KEY (student_id) REFERENCES students(id)
            );
            CREATE TABLE employees (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                role TEXT NOT NULL,
                salary INTEGER NOT NULL,
                manager_id INTEGER
            );
            CREATE TABLE orders (
                order_id INTEGER PRIMARY KEY,
                student_id INTEGER,
                amount REAL NOT NULL,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            INSERT INTO departments VALUES (1, 'Computer Science'), (2, 'AI & Data Science'), (3, 'Electronics');
            INSERT INTO students VALUES
                (1, 'Aarav Patel', 1, 9.2, 2026, 'aarav@uni.edu'),
                (2, 'Maya Verma', 2, 8.9, 2026, 'maya@uni.edu'),
                (3, 'Rohan Nair', 1, 8.4, 2026, NULL),
                (4, 'Ananya Rao', 2, 9.5, 2025, 'ananya@uni.edu'),
                (5, 'Kabir Singh', 3, 7.6, 2026, 'kabir@uni.edu');
            INSERT INTO enrollments VALUES
                (1, 1, 'CS301-SQL', 'A'),
                (2, 1, 'CS402-RAG', 'A'),
                (3, 2, 'CS301-SQL', 'A'),
                (4, 4, 'AI501-LLM', 'A+');
            INSERT INTO employees VALUES
                (1, 'Priya Menon', 'Engineering Manager', 180000, NULL),
                (2, 'Arjun Mehta', 'Backend Engineer', 135000, 1),
                (3, 'Neha Gupta', 'AI Engineer', 145000, 1),
                (4, 'Vikram Das', 'Backend Engineer', 120000, 1),
                (5, 'Sana Ali', 'QA Engineer', 95000, 1);
            INSERT INTO orders VALUES
                (101, 1, 49.0, 'paid', '2026-10-01'),
                (102, 1, 29.0, 'paid', '2026-10-12'),
                (103, 2, 49.0, 'paid', '2026-10-15'),
                (104, 3, 49.0, 'cancelled', '2026-10-18');
            """
        )

        # Defense-in-depth C-level SQLite authorizer
        readonly_allowed = {
            sqlite3.SQLITE_SELECT,
            sqlite3.SQLITE_READ,
            sqlite3.SQLITE_FUNCTION,
        }
        if hasattr(sqlite3, "SQLITE_RECURSIVE"):
            readonly_allowed.add(sqlite3.SQLITE_RECURSIVE)

        dml_allowed = readonly_allowed | {
            sqlite3.SQLITE_INSERT,
            sqlite3.SQLITE_UPDATE,
            sqlite3.SQLITE_DELETE,
            sqlite3.SQLITE_CREATE_TABLE,
            sqlite3.SQLITE_CREATE_INDEX,
            sqlite3.SQLITE_CREATE_VIEW,
            sqlite3.SQLITE_CREATE_TRIGGER,
            sqlite3.SQLITE_CREATE_TEMP_TABLE,
            sqlite3.SQLITE_CREATE_TEMP_VIEW,
            sqlite3.SQLITE_TRANSACTION,
            sqlite3.SQLITE_SAVEPOINT,
        }
        if hasattr(sqlite3, "SQLITE_DROP_VIEW"):
            dml_allowed.add(sqlite3.SQLITE_DROP_VIEW)
        if hasattr(sqlite3, "SQLITE_DROP_INDEX"):
            dml_allowed.add(sqlite3.SQLITE_DROP_INDEX)

        allowed_ops = dml_allowed if mode == "dml" else readonly_allowed

        def _authorizer(action, arg1, arg2, db_name, trigger_name):
            # Never permit loading extensions or touching system catalogs with writes
            if action == sqlite3.SQLITE_FUNCTION and arg2 and str(arg2).lower() in ("load_extension", "fts3_tokenizer"):
                return sqlite3.SQLITE_DENY
            if arg1 and str(arg1).lower().startswith("sqlite_") and action not in (sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ):
                return sqlite3.SQLITE_DENY
            if action not in allowed_ops:
                return sqlite3.SQLITE_DENY
            return sqlite3.SQLITE_OK

        conn.set_authorizer(_authorizer)

        # CPU / recursive CTE step guard (~200,000 VM opcodes max)
        step_counter = {"ticks": 0}

        def _progress_guard():
            step_counter["ticks"] += 1
            return 1 if step_counter["ticks"] > 200 else 0

        conn.set_progress_handler(_progress_guard, 1000)

        # Split single/multi statement safely; return last SELECT/EXPLAIN rows or rowcount
        statements = [s.strip() for s in clean_q.split(";") if s.strip()]
        if len(statements) > 5:
            raise ValueError("Please execute at most 5 statements per run.")

        columns: List[str] = []
        rows: List[List[Any]] = []
        affected = 0

        for stmt in statements:
            cur.execute(stmt)
            if cur.description:
                columns = [desc[0] for desc in cur.description]
                fetched = cur.fetchmany(50)
                rows = [
                    [str(c)[:512] if isinstance(c, str) and len(c) > 512 else c for c in r]
                    for r in fetched
                ]
            else:
                affected = cur.rowcount

        elapsed_ms = round((time.perf_counter() - t_start) * 1000, 2)
        result: Dict[str, Any] = {
            "columns": columns,
            "rows": rows,
            "rowCount": len(rows) if columns else max(0, affected),
            "truncated": bool(columns and len(rows) == 50),
            "executionMs": elapsed_ms,
            "mode": mode,
            "sandboxEngine": "SQLite 3 (:memory: authorizer + opcode limit)",
        }
        if expected_sql:
            try:
                exp_res = execute_sandbox_sql(expected_sql, mode=mode, expected_sql=None)
                cols_match = [c.lower() for c in columns] == [c.lower() for c in exp_res["columns"]]
                rows_match = rows == exp_res["rows"]
                result["expectedMatched"] = bool(cols_match and rows_match)
                result["expectedSummary"] = (
                    f"Expected {exp_res['rowCount']} row(s) with columns [{', '.join(exp_res['columns'])}]"
                )
                result["expectedSample"] = {
                    "columns": exp_res["columns"],
                    "rows": exp_res["rows"][:4],
                }
            except Exception:
                pass
        return result
    except sqlite3.Error as sqle:
        msg = str(sqle)
        if "not authorized" in msg.lower():
            if mode == "readonly":
                raise ValueError("Read-only sandbox mode: only SELECT queries are allowed on this lesson. Data modification is enabled on DML/Design lessons.")
            raise ValueError("Operation blocked by SQL sandbox authorizer.")
        if "interrupted" in msg.lower():
            raise ValueError("Execution aborted: query exceeded isolated CPU step limit.")
        raise ValueError(f"SQL Error: {msg}")
    finally:
        conn.close()
