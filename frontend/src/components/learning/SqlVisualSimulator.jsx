import React, { useState } from "react";
import { Database, ArrowRight, CheckCircle2, Layers, Sparkles, Monitor } from "lucide-react";

const SAMPLE_STUDENTS = [
  { id: 1, name: "Aarav", dept_id: 10, gpa: 9.1, city: "Hyderabad" },
  { id: 2, name: "Diya", dept_id: 20, gpa: 8.4, city: "Bengaluru" },
  { id: 3, name: "Kabir", dept_id: 10, gpa: 9.5, city: "Pune" },
  { id: 4, name: "Meera", dept_id: 30, gpa: 7.8, city: "Chennai" },
  { id: 5, name: "Rohan", dept_id: null, gpa: 8.9, city: "Delhi" },
];

const SAMPLE_DEPTS = [
  { dept_id: 10, dept_name: "Computer Science", building: "Block A" },
  { dept_id: 20, dept_name: "Data Science", building: "Block B" },
  { dept_id: 40, dept_name: "Robotics", building: "Block D" },
];

export function buildSqlVisualScenario(topicId = "") {
  const id = String(topicId || "").toLowerCase();

  if (id.includes("sql-l5") || id.includes("relations") || id.includes("join")) {
    return {
      mode: "join",
      appTitle: "Campus Placement Portal — Student & Department View",
      query: "SELECT s.name, d.dept_name FROM students s LEFT JOIN departments d ON s.dept_id = d.dept_id;",
      leftTable: { name: "students (s)", cols: ["id", "name", "dept_id"], rows: SAMPLE_STUDENTS },
      rightTable: { name: "departments (d)", cols: ["dept_id", "dept_name"], rows: SAMPLE_DEPTS },
      predictQuestion: "How many output rows are returned by this LEFT JOIN (students has 5 rows; Rohan has dept_id = NULL)?",
      predictOptions: ["3 rows (only matching dept_id)", "5 rows (Rohan kept with NULL dept_name)", "6 rows (including Robotics Block D)"],
      correctPredictIndex: 1,
      steps: [
        {
          clause: "FROM students s",
          title: "Load Left Table (students)",
          what: "SQL starts with all 5 rows from the driving left table `students`.",
          why: "LEFT JOIN preserves every row from the left table regardless of whether a match exists on the right.",
          expected: "5 left candidate rows ready with join keys: 10, 20, 10, 30, NULL.",
          mistake: "Assuming JOIN happens after SELECT. Joins execute immediately in the FROM phase.",
          matchedIds: [1, 2, 3, 4, 5],
          unmatchedIds: [],
          rightMatchedDeptIds: [],
          resultRows: SAMPLE_STUDENTS.map((s) => [s.name, "pending..."]),
          appCards: [],
        },
        {
          clause: "LEFT JOIN departments d ON s.dept_id = d.dept_id",
          title: "Match Join Keys (`dept_id`)",
          what: "Matches `dept_id` 10 & 20 against `departments`. Note `dept_id = 30` (Meera) & `NULL` (Rohan) have no match in `departments`.",
          why: "INNER JOIN would drop Meera and Rohan, whereas LEFT JOIN retains them and pads right-side columns with NULL.",
          expected: "3 matched rows (Aarav, Diya, Kabir) + 2 preserved left rows (Meera, Rohan -> NULL).",
          mistake: "Using WHERE d.dept_name = 'Computer Science' after LEFT JOIN silently turns it into an INNER JOIN!",
          matchedIds: [1, 2, 3],
          unmatchedIds: [4, 5],
          rightMatchedDeptIds: [10, 20],
          resultRows: [
            ["Aarav", "Computer Science"],
            ["Diya", "Data Science"],
            ["Kabir", "Computer Science"],
            ["Meera", "NULL"],
            ["Rohan", "NULL"],
          ],
          appCards: [
            { title: "Aarav", badge: "Computer Science" },
            { title: "Diya", badge: "Data Science" },
            { title: "Kabir", badge: "Computer Science" },
            { title: "Meera", badge: "Unassigned (NULL)" },
            { title: "Rohan", badge: "Unassigned (NULL)" },
          ],
        },
        {
          clause: "SELECT s.name, d.dept_name",
          title: "Project Columns to Application UI",
          what: "Projects only `name` and `dept_name` for the portal roster cards.",
          why: "Selecting only needed columns prevents transferring sensitive or unused fields over the API.",
          expected: "Clean 5-row result mapped directly to UI roster badges.",
          mistake: "Returning SELECT * in production APIs couples backend table changes to frontend UI bugs.",
          matchedIds: [1, 2, 3],
          unmatchedIds: [4, 5],
          rightMatchedDeptIds: [10, 20],
          resultRows: [
            ["Aarav", "Computer Science"],
            ["Diya", "Data Science"],
            ["Kabir", "Computer Science"],
            ["Meera", "NULL"],
            ["Rohan", "NULL"],
          ],
          appCards: [
            { title: "Aarav", badge: "Computer Science" },
            { title: "Diya", badge: "Data Science" },
            { title: "Kabir", badge: "Computer Science" },
            { title: "Meera", badge: "Unassigned" },
            { title: "Rohan", badge: "Unassigned" },
          ],
        },
      ],
    };
  }

  if (id.includes("sql-l4") || id.includes("sql-l6") || id.includes("group") || id.includes("window")) {
    return {
      mode: "group",
      appTitle: "Admin Analytics — Department Merit Dashboard",
      query: "SELECT dept_id, COUNT(*) AS count, ROUND(AVG(gpa), 2) AS avg_gpa FROM students WHERE dept_id IS NOT NULL GROUP BY dept_id HAVING AVG(gpa) >= 8.4;",
      leftTable: { name: "students", cols: ["id", "name", "dept_id", "gpa"], rows: SAMPLE_STUDENTS },
      predictQuestion: "Why can't we use WHERE AVG(gpa) >= 8.4 instead of HAVING AVG(gpa) >= 8.4?",
      predictOptions: [
        "WHERE runs before GROUP BY aggregates rows, while HAVING filters grouped buckets",
        "AVG only works with integer columns in WHERE",
        "WHERE and HAVING are identical aliases in SQL",
      ],
      correctPredictIndex: 0,
      steps: [
        {
          clause: "WHERE dept_id IS NOT NULL",
          title: "Filter Out NULL Department Rows",
          what: "Eliminates Rohan (`dept_id = NULL`) before any grouping buckets are created.",
          why: "Filtering early shrinks the input before expensive sorting or hashing for GROUP BY.",
          expected: "4 valid student rows move into grouping stage.",
          mistake: "Checking `dept_id != NULL` returns unknown instead of skipping NULLs; always use IS NOT NULL.",
          matchedIds: [1, 2, 3, 4],
          unmatchedIds: [5],
          resultRows: [
            ["10", "Aarav (9.1), Kabir (9.5)", "..."],
            ["20", "Diya (8.4)", "..."],
            ["30", "Meera (7.8)", "..."],
          ],
          appCards: [],
        },
        {
          clause: "GROUP BY dept_id -> HAVING AVG(gpa) >= 8.4",
          title: "Collapse Buckets & Filter Aggregates",
          what: "Computes COUNT and AVG(gpa) per bucket: Dept 10 (avg 9.30), Dept 20 (avg 8.40), Dept 30 (avg 7.80 -> excluded by HAVING).",
          why: "GROUP BY reduces multiple detail rows into one summary row per distinct `dept_id`, then HAVING drops Dept 30.",
          expected: "2 aggregated summary rows (Dept 10 and Dept 20).",
          mistake: "Selecting unaggregated columns like `name` alongside GROUP BY `dept_id` causes ambiguity/errors.",
          matchedIds: [1, 2, 3],
          unmatchedIds: [4, 5],
          resultRows: [
            ["10", "2 students", "9.30"],
            ["20", "1 student", "8.40"],
          ],
          appCards: [
            { title: "Dept 10 Metric", badge: "Avg GPA: 9.30 (2 students)" },
            { title: "Dept 20 Metric", badge: "Avg GPA: 8.40 (1 student)" },
          ],
        },
      ],
    };
  }

  if (id.includes("sql-l3") || id.includes("sql-l8") || id.includes("dml") || id.includes("transaction")) {
    return {
      mode: "transaction",
      appTitle: "Ledger / Student Record Mutation & Rollback Check",
      query: "BEGIN;\nUPDATE students SET gpa = 9.3 WHERE name = 'Aarav';\nCOMMIT; -- vs ROLLBACK restores prior state",
      leftTable: { name: "students", cols: ["id", "name", "dept_id", "gpa"], rows: SAMPLE_STUDENTS },
      predictQuestion: "If an error occurs before COMMIT and ROLLBACK runs, what is stored permanently?",
      predictOptions: [
        "Half of the UPDATE remains visible",
        "The database atomically reverts all uncommitted edits to pre-BEGIN values",
        "The table schema is reset to empty",
      ],
      correctPredictIndex: 1,
      steps: [
        {
          clause: "BEGIN TRANSACTION -> Locate Target Row",
          title: "Acquire Row State Snapshot",
          what: "Locates Aarav (`id = 1, gpa = 9.1`) inside an isolated transaction boundary before mutating.",
          why: "Always verify the WHERE predicate before running UPDATE/DELETE so you never modify every row.",
          expected: "Only `id = 1` flagged for GPA adjustment.",
          mistake: "Running UPDATE/DELETE without a WHERE clause mutates every row in the table!",
          matchedIds: [1],
          unmatchedIds: [2, 3, 4, 5],
          resultRows: [["1", "Aarav", "9.1 -> pending 9.3"]],
          appCards: [{ title: "Aarav (Staged)", badge: "Pending GPA: 9.3" }],
        },
        {
          clause: "COMMIT / ROLLBACK Atomicity",
          title: "Finalize Committed Application State",
          what: "On COMMIT, `gpa = 9.3` becomes durable for all readers; on ROLLBACK, Aarav remains at `9.1`.",
          why: "ACID Atomicity guarantees all-or-nothing persistence so partial failures never corrupt records.",
          expected: "Updated row `id = 1, name = Aarav, gpa = 9.3` cleanly reflected in student card.",
          mistake: "Forgetting ROLLBACK on caught backend exceptions leaves locks held or partial commits behind.",
          matchedIds: [1],
          unmatchedIds: [],
          resultRows: [["1", "Aarav", "9.3 (Committed)"]],
          appCards: [{ title: "Aarav (Verified)", badge: "Saved GPA: 9.3" }],
        },
      ],
    };
  }

  // Default SQL Visual Trace: SELECT + WHERE + ORDER BY + Application Preview
  return {
    mode: "select",
    appTitle: "Placement Shortlist UI — High GPA Candidates",
    query: "SELECT name, gpa, city FROM students WHERE gpa >= 8.5 ORDER BY gpa DESC;",
    leftTable: { name: "students", cols: ["id", "name", "gpa", "city"], rows: SAMPLE_STUDENTS },
    predictQuestion: "Which candidate appears FIRST in the UI shortlist after ORDER BY gpa DESC?",
    predictOptions: ["Aarav (9.1)", "Kabir (9.5)", "Diya (8.4)"],
    correctPredictIndex: 1,
    steps: [
      {
        clause: "FROM students",
        title: "Scan Source Relation",
        what: "Reads all 5 candidate tuples from the stored `students` relation.",
        why: "Understanding logical query execution order (FROM -> WHERE -> ORDER BY -> SELECT) avoids aliasing bugs.",
        expected: "All 5 source rows scanned into working set.",
        mistake: "Thinking SELECT runs first; aliases created in SELECT cannot be filtered inside WHERE.",
        matchedIds: [1, 2, 3, 4, 5],
        unmatchedIds: [],
        resultRows: SAMPLE_STUDENTS.map((s) => [s.name, s.gpa, s.city]),
        appCards: [],
      },
      {
        clause: "WHERE gpa >= 8.5",
        title: "Evaluate Row Predicate (`gpa >= 8.5`)",
        what: "Tests every row: Aarav (9.1 ✓), Kabir (9.5 ✓), Rohan (8.9 ✓) pass; Diya (8.4 ✗) & Meera (7.8 ✗) are filtered out.",
        why: "Evaluates row-by-row boolean predicates before sorting or projection.",
        expected: "3 matching candidates retained.",
        mistake: "Using `=` with NULL values or quoting numeric thresholds as strings can skew filtering.",
        matchedIds: [1, 3, 5],
        unmatchedIds: [2, 4],
        resultRows: [
          ["Aarav", 9.1, "Hyderabad"],
          ["Kabir", 9.5, "Pune"],
          ["Rohan", 8.9, "Delhi"],
        ],
        appCards: [],
      },
      {
        clause: "ORDER BY gpa DESC -> SELECT name, gpa, city",
        title: "Sort Matches & Render Application UI",
        what: "Sorts surviving candidates descending by GPA (Kabir 9.5 -> Aarav 9.1 -> Rohan 8.9) and sends rows to the frontend.",
        why: "Ordering guarantees deterministic UI lists and stable top-N shortlists.",
        expected: "Sorted 3-row shortlist rendered as candidate cards below.",
        mistake: "Relying on implicit table order without an explicit ORDER BY clause causes flaky results.",
        matchedIds: [3, 1, 5],
        unmatchedIds: [2, 4],
        resultRows: [
          ["Kabir", 9.5, "Pune"],
          ["Aarav", 9.1, "Hyderabad"],
          ["Rohan", 8.9, "Delhi"],
        ],
        appCards: [
          { title: "#1 Kabir (Pune)", badge: "GPA 9.5" },
          { title: "#2 Aarav (Hyderabad)", badge: "GPA 9.1" },
          { title: "#3 Rohan (Delhi)", badge: "GPA 8.9" },
        ],
      },
    ],
  };
}

/**
 * Interactive visual renderer plugged into VisualLearningWorkspace for SQL lessons.
 * Shows Source Tables -> Highlighted Query -> Result Set -> Mock App Behavior + Prediction check.
 */
export function SqlVisualStageCanvas({ scenario, stepData }) {
  const [selectedPred, setSelectedPred] = useState(null);

  if (!scenario || !stepData) return null;

  return (
    <div className="space-y-4 w-full" data-testid="sql-visual-stage">
      {/* 1. SQL Clause Execution Banner */}
      <div className="p-3 rounded-2xl bg-secondary-950 text-secondary-100 border border-border font-mono text-xs space-y-1.5">
        <div className="flex items-center justify-between gap-2 text-[10px] uppercase tracking-wider text-primary-400">
          <span className="flex items-center gap-1.5">
            <Database className="w-3.5 h-3.5" /> Active Query Stage
          </span>
          <span className="px-2 py-0.5 rounded bg-primary-600/25 border border-primary-400/40 text-primary-300 font-bold">
            {stepData.clause}
          </span>
        </div>
        <div className="text-emerald-300 whitespace-pre-wrap leading-relaxed">{scenario.query}</div>
      </div>

      {/* 2. Source Data Table(s) -> Result Table */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-3">
        {/* Source Table */}
        <div className="rounded-2xl border border-border bg-surface overflow-hidden">
          <div className="px-3 py-2 bg-surface-2 border-b border-border flex items-center justify-between text-[11px] font-mono font-bold text-text-primary">
            <span>SOURCE: {scenario.leftTable.name}</span>
            <span className="text-text-muted">{scenario.leftTable.rows.length} rows</span>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-[11px] font-mono text-left">
              <thead>
                <tr className="border-b border-border text-text-muted">
                  {scenario.leftTable.cols.map((col) => (
                    <th key={col} className="px-2.5 py-1.5">{col}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {scenario.leftTable.rows.map((r) => {
                  const isMatch = (stepData.matchedIds || []).includes(r.id);
                  const isExcluded = (stepData.unmatchedIds || []).includes(r.id);
                  return (
                    <tr
                      key={r.id}
                      className={`border-b border-border/50 last:border-0 transition-colors ${
                        isMatch
                          ? "bg-emerald-500/12 text-text-primary font-semibold"
                          : isExcluded
                            ? "opacity-45 bg-rose-500/5 line-through"
                            : "text-text-secondary"
                      }`}
                    >
                      {scenario.leftTable.cols.map((col) => (
                        <td key={col} className="px-2.5 py-1.5">
                          {r[col] === null ? <span className="italic text-text-muted">NULL</span> : String(r[col])}
                        </td>
                      ))}
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>

        {/* Right / Result Set */}
        <div className="rounded-2xl border border-primary-500/35 bg-surface overflow-hidden flex flex-col justify-between">
          <div>
            <div className="px-3 py-2 bg-primary-50 dark:bg-primary-900/25 border-b border-border flex items-center justify-between text-[11px] font-mono font-bold text-primary-700 dark:text-primary-300">
              <span className="flex items-center gap-1">
                <ArrowRight className="w-3.5 h-3.5" /> QUERY OUTPUT SNAPSHOT
              </span>
              <span>{(stepData.resultRows || []).length} rows</span>
            </div>
            <div className="p-2.5 overflow-x-auto">
              <table className="w-full text-[11px] font-mono text-left">
                <tbody>
                  {(stepData.resultRows || []).map((row, idx) => (
                    <tr key={idx} className="border-b border-border/50 last:border-0">
                      {row.map((cell, cIdx) => (
                        <td key={cIdx} className="px-2 py-1 text-text-primary">
                          {cell === "NULL" ? <span className="italic text-text-muted">NULL</span> : String(cell)}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {/* Join Partner Table preview when in JOIN mode */}
          {scenario.rightTable && (
            <div className="px-3 py-2 border-t border-border bg-surface-2/70 text-[10px] font-mono text-text-secondary">
              <span className="font-bold text-text-primary">Joined Partner ({scenario.rightTable.name}): </span>
              {scenario.rightTable.rows.map((d) => (
                <span
                  key={d.dept_id}
                  className={`inline-block mr-2 px-1.5 py-0.5 rounded ${
                    (stepData.rightMatchedDeptIds || []).includes(d.dept_id)
                      ? "bg-emerald-500/20 text-emerald-700 dark:text-emerald-300 font-bold"
                      : "bg-surface border border-border"
                  }`}
                >
                  {d.dept_id}: {d.dept_name}
                </span>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* 3. Simulated Application Output UI */}
      {stepData.appCards?.length > 0 && (
        <div className="rounded-2xl border border-border bg-surface p-3.5 space-y-2">
          <div className="flex items-center gap-1.5 text-[11px] font-mono font-bold uppercase tracking-wider text-text-muted">
            <Monitor className="w-3.5 h-3.5 text-primary-600 dark:text-primary-400" />
            <span>Application UI Behavior ({scenario.appTitle})</span>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
            {stepData.appCards.map((card, i) => (
              <div
                key={i}
                className="px-3 py-2 rounded-xl bg-surface-2 border border-border flex items-center justify-between gap-2 text-xs"
              >
                <span className="font-semibold text-text-primary truncate">{card.title}</span>
                <span className="px-2 py-0.5 rounded-full text-[10px] font-mono font-bold bg-primary-500/15 text-primary-700 dark:text-primary-300 shrink-0">
                  {card.badge}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* 4. Predict-the-Output Quick Check */}
      {scenario.predictQuestion && (
        <div className="rounded-2xl border border-border bg-surface p-3.5 space-y-2">
          <div className="flex items-center justify-between gap-2">
            <span className="text-[11px] font-mono font-bold uppercase tracking-wider text-primary-600 dark:text-primary-400 flex items-center gap-1">
              <Sparkles className="w-3.5 h-3.5" /> Predict Before You Run
            </span>
            {selectedPred !== null && (
              <span
                className={`text-[11px] font-bold ${
                  selectedPred === scenario.correctPredictIndex
                    ? "text-emerald-600 dark:text-emerald-400"
                    : "text-rose-600 dark:text-rose-400"
                }`}
              >
                {selectedPred === scenario.correctPredictIndex ? "Correct ✓" : "Re-check clause order above"}
              </span>
            )}
          </div>
          <p className="text-xs font-medium text-text-primary">{scenario.predictQuestion}</p>
          <div className="flex flex-wrap gap-2">
            {scenario.predictOptions.map((opt, idx) => (
              <button
                key={idx}
                type="button"
                onClick={() => setSelectedPred(idx)}
                className={`px-3 py-1.5 rounded-xl text-xs font-medium border transition-colors cursor-pointer ${
                  selectedPred === idx
                    ? idx === scenario.correctPredictIndex
                      ? "bg-emerald-600 text-white border-emerald-600"
                      : "bg-rose-600 text-white border-rose-600"
                    : "bg-surface-2 hover:bg-surface-hover border-border text-text-primary"
                }`}
              >
                {opt}
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
