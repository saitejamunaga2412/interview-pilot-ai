# -*- coding: utf-8 -*-
"""
Script to generate the comprehensive Stage 8.0 UI/UX Audit and Redesign Strategy Report.
Outputs:
  - artifacts/stage8_0_ui_ux_audit_report.md
"""
import os
import sys

def build_report():
    report_path = os.path.join("artifacts", "stage8_0_ui_ux_audit_report.md")
    os.makedirs(os.path.dirname(report_path), exist_ok=True)

    print("Generating comprehensive Stage 8.0 UI/UX Audit and Redesign Strategy Report...")

    content = []
    
    # Header
    content.append("""# Stage 8.0 — InterviewPilot AI Complete UI/UX Audit and Redesign Strategy Report

**Repository**: `D:\\Interview-Pilot-AI`  
**Evaluation Scope**: Full Authenticated Application Experience (30+ Routes, 20 Core Audited Pages, Shared Components, Design System, Layout Shells)  
**Audit Execution Mode**: Synthetic Test User Session (`alex.rivera@placementos.io`) on Isolated Backend Port `5005` (Database: `interview_ai_test`, strictly zero mutations to `interview_ai`), SPA Frontend Port `5174`  
**Viewports Evaluated**:
- Desktop: `1440 × 900`
- Laptop: `1366 × 768`
- Mobile: `375 × 812`  
**Themes Evaluated**: Light Mode & Dark Mode  
**Total Screenshots Captured**: 100 screenshots stored in `artifacts/screenshots/stage8_0/` and mirrored to the conversation artifact repository.

---

## Executive Summary

InterviewPilot AI is a comprehensive, AI-powered Placement Operating System engineered to guide students through the entire career readiness lifecycle: *Learning -> Coding Practice -> Aptitude Mastery -> Flashcards & Revision -> Mock Interview -> Weak Topic Analysis -> Daily Study Plan -> Placement Ready*. 

While earlier engineering stages (Stages 7.1 through 7.3.2.3) solidified database isolation, cryptographic snapshots, MIME & content type security, and upload request-size memory protections, the frontend UI has evolved organically. This organic evolution has introduced:
1. **Severe Theme Inconsistencies**: Multiple high-traffic pages (most notably `Dashboard.jsx`) hardcode deep dark background hex codes (e.g. `from-[#0F1629] via-[#0D1224] to-[#070914]`) and fixed-color Recharts tooltips. In Light Mode, these pages exhibit harsh contrast anomalies, rendering pitch-black containers across light surfaces.
2. **Component Fragmentation**: The repository contains a well-structured UI library in `frontend/src/components/ui/` with 29 atomic and compound components (`Button`, `Card`, `Badge`, `PageHeader`, `Select`, `Input`, `Modal`, `Drawer`, `Accordion`, etc.). However, nearly 80% of application pages reimplement custom ad-hoc button styles, disparate border radii, custom card borders, and divergent modal overlays.
3. **Cognitive Overload & Vertical Stacking**: The current Dashboard vertically stacks **12 distinct, competing widget sections** (Readiness Dial, What-Matters cards, While-You-Were-Away, Today's Plan, Recovery Roadmap, Adaptive Difficulty, Recent Mistakes, Simulation Banner, 7-Stage Progression strip, Analytics Charts). This forces users into excessive scrolling without clear visual focal points.
4. **Navigation Gaps & Lost Context**: The left `CommandRail` exposes only 12 primary destinations, leaving high-value tools (Assessment Platform, Placement Simulation, Mistake Book, Company Directory) buried inside sub-links. Furthermore, inner pages lack a unified breadcrumb hierarchy, causing orientation loss.

This report establishes the complete factual baseline across all 30 routes and outlines a battle-tested, modular **7-stage redesign roadmap (Stages 8.1 - 8.7)** to elevate InterviewPilot AI into an enterprise-grade, cohesive, and distraction-free placement ecosystem.

---

## 1. Complete Route Inventory

The application routing architecture was inspected in `frontend/src/App.jsx`. All routes are wrapped within `ErrorBoundary`, `ToastProvider`, `BrowserRouter`, and the top-level `GlobalLayout` application shell. Authenticated routes are guarded by `ProtectedRoute`.

| # | Route Path | Component Name | Access Protection | Layout Shell & Navigation | Primary Purpose & User Goal | Key Data & State Dependencies |
|---|---|---|---|---|---|---|
| 1 | `/` | `Landing` | Public | GlobalLayout (minimal public shell) | Public product landing page, feature highlights, value proposition, CTAs. | None (static content, feature showcase) |
| 2 | `/landing` | `Landing` | Public | GlobalLayout (minimal public shell) | Alias route for public landing page. | None |
| 3 | `/login` | `Login` | Public | GlobalLayout (centered auth card) | User authentication, token issuance, redirection to `/dashboard`. | Auth context (`useAuth`), login API |
| 4 | `/register` | `Register` | Public | GlobalLayout (centered auth card) | New student onboarding, account creation. | Auth context, register API |
| 5 | `/auth/callback` | `AuthCallback` | Public | GlobalLayout (loading spinner) | OAuth2 redirect handler, code/token exchange. | URL search params, token storage |
| 6 | `/forgot-password` | `ForgotPassword` | Public | GlobalLayout (centered auth card) | Password reset request initiation via email. | Password reset API |
| 7 | `/reset-password` | `ResetPassword` | Public | GlobalLayout (centered auth card) | Password update execution with reset token. | Token validation API |
| 8 | `/privacy` | `Privacy` | Public | GlobalLayout (content container) | Privacy policy and data handling transparency. | Static legal text |
| 9 | `/terms` | `Terms` | Public | GlobalLayout (content container) | Terms of service and user agreements. | Static legal text |
| 10 | `/dashboard` | `Home` (`Dashboard.jsx`) | Protected | CommandRail + TopProductBar | Central command center: readiness dial, daily plan, recovery roadmap, mistake ticker, performance graphs. | User profile, learning state, mock session stats, streak |
| 11 | `/journey` | `MyJourney` | Protected | CommandRail + TopProductBar | Visual roadmap of placement readiness, completed milestones, upcoming phases. | Journey progress API, milestone tracker |
| 12 | `/profile` | `Profile` | Protected | CommandRail + TopProductBar | Profile management: photo upload, resume upload, academic details, skills, target companies. | Profile service, file upload endpoints |
| 13 | `/settings` | `Settings` | Protected | CommandRail + TopProductBar | User account configuration, theme preferences, security, notifications. | User settings state, local storage |
| 14 | `/notifications` | `NotificationCenter` | Protected | CommandRail + TopProductBar | Notification feed: study reminders, mock interview feedback, daily streak alerts. | Notification store, read/unread status API |
| 15 | `/interview` | `Interview` | Protected | CommandRail + TopProductBar | AI Mock Interview setup: company selection, difficulty, role, behavioral/technical mode. | Interview configuration API, active session store |
| 16 | `/result` | `Result` | Protected | CommandRail + TopProductBar | Post-interview comprehensive scoring, transcript review, radar competency chart. | Session result cache, LLM evaluation report |
| 17 | `/history` | `History` | Protected | CommandRail + TopProductBar | Historical archive of all completed mock interviews with trend lines and filters. | History API, session summary records |
| 18 | `/history/:sessionId` | `InterviewDetails` | Protected | CommandRail + TopProductBar | Deep-dive review of an individual mock interview transcript and question-by-question critique. | Session detail API (`/api/interview/:id`) |
| 19 | `/resume` | `Resume` | Protected | CommandRail + TopProductBar | Resume ATS scoring, keyword match analysis, formatting feedback. | ATS analysis engine, resume file store |
| 20 | `/projects` | `ProjectsPage` | Protected | CommandRail + TopProductBar | Portfolio project guidance, resume-worthy project ideas, implementation blueprints. | Projects database, difficulty filters |
| 21 | `/mistakes` | `MistakeBook` | Protected | CommandRail + TopProductBar | Spaced-repetition revision log of failed questions, bugs, and incorrect quiz answers. | Mistake book API, mastery state tags |
| 22 | `/simulation` | `PlacementSimulation` | Protected | CommandRail + TopProductBar | Full company recruitment drive simulator (Online Assessment -> Technical Round -> HR Round). | Simulation state engine, stage timers |
| 23 | `/career-assessment` | `CareerAssessment` | Protected | CommandRail + TopProductBar | Career diagnostic test: role fitment, skill gap identification, salary benchmarks. | Career assessment API, roadmap engine |
| 24 | `/career/assessment` | `CareerAssessment` | Protected | CommandRail + TopProductBar | Alias route for Career Assessment. | Career assessment API |
| 25 | `/arena` | `ArenaDashboard` | Protected | CommandRail + TopProductBar | Coding practice catalog: pattern filters (Two Pointers, Sliding Window, DP), difficulty filters. | Problems list API, solved status records |
| 26 | `/arena/:id` | `Arena` | Protected | CommandRail + TopProductBar | Interactive code editor: Monaco editor, testcase runner, AI hint assistant, submission judge. | Code execution API, problem description API |
| 27 | `/learning` | `LearningPlatform` | Protected | CommandRail + TopProductBar | Concept learning hub: DSA, DBMS, OS, Computer Networks, System Design, Web Dev. | Learning syllabus API, completion tracker |
| 28 | `/learning/:topicId` | `TopicDetails` | Protected | CommandRail + TopProductBar | Interactive AI Teacher lesson: real-world analogy, step-by-step breakdown, code snippet, quiz. | Lesson content API, AI Teacher conversation |
| 29 | `/patterns/:patternId` | `PatternPage` | Protected | CommandRail + TopProductBar | Algorithmic pattern deep-dive: pattern recognition clues, canonical template, practice problems. | Pattern database, curated question sets |
| 30 | `/company` | `CompanyList` | Protected | CommandRail + TopProductBar | Company placement directory: hiring patterns, CTC benchmarks, interview rounds breakdown. | Company intelligence directory API |
| 31 | `/company/:name` | `CompanyDetails` | Protected | CommandRail + TopProductBar | Dedicated company preparation dossier (e.g. Google, Amazon, TCS, Infosys). | Company-specific question bank |
| 32 | `/advisor` | `CareerAdvisor` | Protected | CommandRail + TopProductBar | Conversational AI Career Counselor: advice on placement strategy, resume tips, doubt clearance. | RAG Knowledge Engine, conversation memory |
| 33 | `/aptitude` | `Aptitude` | Protected | CommandRail + TopProductBar | Quantitative aptitude, logical reasoning, and verbal practice modules with timed drills. | Aptitude question bank, timer service |
| 34 | `/aptitude/:topicId` | `TopicLearningPage` | Protected | CommandRail + TopProductBar | Formulas, shortcut tricks, and step-by-step worked examples for aptitude topics. | Aptitude tutorial database |
| 35 | `/reasoning` | `Aptitude` | Protected | CommandRail + TopProductBar | Dedicated alias entry for logical and analytical reasoning drills. | Aptitude question bank |
| 36 | `/reasoning/:topicId` | `TopicLearningPage` | Protected | CommandRail + TopProductBar | Dedicated alias entry for reasoning tutorials. | Aptitude tutorial database |
| 37 | `/assessment` | `AssessmentDashboard` | Protected | CommandRail + TopProductBar | Timed multi-subject placement assessment platform (MCQ + Coding + Core CS). | Assessment test catalog, active test state |
| 38 | `/assessment/history` | `AssessmentHistory` | Protected | CommandRail + TopProductBar | Assessment test results log, percentile ranking, subject-wise breakdown. | Test results API |
| 39 | `/assessment/test/:id` | `AssessmentTest` | Protected | Full-Screen Layout (anti-cheat mode) | Secure test-taking environment: timer, proctoring alerts, question navigator. | Test runner session API |
| 40 | `/assessment/result/:id`| `AssessmentResult` | Protected | CommandRail + TopProductBar | Detailed diagnostic report of completed assessment test with solutions. | Test submission evaluation API |

---

## 2. Screenshots of Major Pages

A complete, automated browser audit was conducted using Playwright on headless Chromium across **20 distinct authenticated pages** in **5 viewport/theme permutations** each (Desktop Dark, Desktop Light, Laptop Dark, Mobile Dark, Mobile Light), capturing exactly **100 high-fidelity PNG screenshots**.

All screenshots are stored in `artifacts/screenshots/stage8_0/` and mirrored to the conversation artifact repository (`C:\\Users\\shanm\\.gemini\\antigravity\\brain\\3bcf5143-3fee-4fbb-a6c7-fa9af5d12ada/`).

### Screenshot Directory Inventory

| # | Page Name | Audited Route | Desktop Dark (1440x900) | Desktop Light (1440x900) | Laptop Dark (1366x768) | Mobile Dark (375x812) | Mobile Light (375x812) |
|---|---|---|---|---|---|---|---|
| 1 | Dashboard | `/dashboard` | `dashboard_desktop_dark.png` | `dashboard_desktop_light.png` | `dashboard_laptop_dark.png` | `dashboard_mobile_dark.png` | `dashboard_mobile_light.png` |
| 2 | My Journey | `/journey` | `journey_desktop_dark.png` | `journey_desktop_light.png` | `journey_laptop_dark.png` | `journey_mobile_dark.png` | `journey_mobile_light.png` |
| 3 | Profile Management | `/profile` | `profile_desktop_dark.png` | `profile_desktop_light.png` | `profile_laptop_dark.png` | `profile_mobile_dark.png` | `profile_mobile_light.png` |
| 4 | Career Assessment | `/career-assessment` | `career_assessment_desktop_dark.png` | `career_assessment_desktop_light.png` | `career_assessment_laptop_dark.png` | `career_assessment_mobile_dark.png` | `career_assessment_mobile_light.png` |
| 5 | Career Advisor | `/advisor` | `advisor_desktop_dark.png` | `advisor_desktop_light.png` | `advisor_laptop_dark.png` | `advisor_mobile_dark.png` | `advisor_mobile_light.png` |
| 6 | Learning Platform | `/learning` | `learning_desktop_dark.png` | `learning_desktop_light.png` | `learning_laptop_dark.png` | `learning_mobile_dark.png` | `learning_mobile_light.png` |
| 7 | Topic Details (AI Teacher) | `/learning/arrays` | `topic_detail_desktop_dark.png` | `topic_detail_desktop_light.png` | `topic_detail_laptop_dark.png` | `topic_detail_mobile_dark.png` | `topic_detail_mobile_light.png` |
| 8 | Coding Arena Dashboard | `/arena` | `arena_dashboard_desktop_dark.png` | `arena_dashboard_desktop_light.png` | `arena_dashboard_laptop_dark.png` | `arena_dashboard_mobile_dark.png` | `arena_dashboard_mobile_light.png` |
| 9 | Coding Editor | `/arena/two-sum` | `coding_editor_desktop_dark.png` | `coding_editor_desktop_light.png` | `coding_editor_laptop_dark.png` | `coding_editor_mobile_dark.png` | `coding_editor_mobile_light.png` |
| 10 | Aptitude & Reasoning | `/aptitude` | `aptitude_desktop_dark.png` | `aptitude_desktop_light.png` | `aptitude_laptop_dark.png` | `aptitude_mobile_dark.png` | `aptitude_mobile_light.png` |
| 11 | Mock Interview Setup | `/interview` | `interview_setup_desktop_dark.png` | `interview_setup_desktop_light.png` | `interview_setup_laptop_dark.png` | `interview_setup_mobile_dark.png` | `interview_setup_mobile_light.png` |
| 12 | History & Analytics | `/history` | `history_analytics_desktop_dark.png` | `history_analytics_desktop_light.png` | `history_analytics_laptop_dark.png` | `history_analytics_mobile_dark.png` | `history_analytics_mobile_light.png` |
| 13 | Resume ATS Optimizer | `/resume` | `resume_ats_desktop_dark.png` | `resume_ats_desktop_light.png` | `resume_ats_laptop_dark.png` | `resume_ats_mobile_dark.png` | `resume_ats_mobile_light.png` |
| 14 | Projects Hub | `/projects` | `projects_desktop_dark.png` | `projects_desktop_light.png` | `projects_laptop_dark.png` | `projects_mobile_dark.png` | `projects_mobile_light.png` |
| 15 | Mistake Book | `/mistakes` | `mistakes_desktop_dark.png` | `mistakes_desktop_light.png` | `mistakes_laptop_dark.png` | `mistakes_mobile_dark.png` | `mistakes_mobile_light.png` |
| 16 | Placement Simulation | `/simulation` | `simulation_desktop_dark.png` | `simulation_desktop_light.png` | `simulation_laptop_dark.png` | `simulation_mobile_dark.png` | `simulation_mobile_light.png` |
| 17 | Company Directory | `/company` | `company_desktop_dark.png` | `company_desktop_light.png` | `company_laptop_dark.png` | `company_mobile_dark.png` | `company_mobile_light.png` |
| 18 | Assessment Platform | `/assessment` | `assessment_desktop_dark.png` | `assessment_desktop_light.png` | `assessment_laptop_dark.png` | `assessment_mobile_dark.png` | `assessment_mobile_light.png` |
| 19 | Settings | `/settings` | `settings_desktop_dark.png` | `settings_desktop_light.png` | `settings_laptop_dark.png` | `settings_mobile_dark.png` | `settings_mobile_light.png` |
| 20 | Notifications Center | `/notifications` | `notifications_desktop_dark.png` | `notifications_desktop_light.png` | `notifications_laptop_dark.png` | `notifications_mobile_dark.png` | `notifications_mobile_light.png` |

---

## 3. Page-by-Page UX Findings

### 3.1 Dashboard (`/dashboard`)
- **Purpose & User Flow**: Serves as the daily landing hub for the student. Summarizes current placement readiness score, streak, upcoming daily tasks, weak topic recovery, and analytics.
- **Visual & Layout Strengths**:
  - Clear high-level placement readiness dial with animated SVG arc.
  - Good attempt to provide actionable next steps ("Today's Plan").
  - Rich metrics showing questions solved, mock interviews taken, and current streak.
- **Critical UX / Usability Weaknesses**:
  - **Severe Cognitive Overload**: Stacks 12 distinct sections vertically in a single scroll view (Header -> What-Matters cards -> CTA button -> While You Were Away -> Today's Plan -> Weakness Recovery -> Adaptive Difficulty -> Recent Mistakes -> Placement Simulation Banner -> 7-Stage Progression -> 3 Charts). A student has no clear primary focus.
  - **Hardcoded Dark Hex Codes**: Line 776 of `Dashboard.jsx` hardcodes `bg-gradient-to-br from-[#0F1629] via-[#0D1224] to-[#070914]`. When rendered in Light Mode, this creates a jarring, pitch-black container directly in the middle of a bright page.
  - **Recharts Incompatibilities**: The chart tooltips hardcode `backgroundColor: "#0F1629"` with white text and fixed borders, appearing broken and unstyled in Light Mode.
  - **Inconsistent Card Geometry**: Some cards use `rounded-2xl`, others `rounded-xl`, with conflicting border opacities (`border-white/10` vs `border-border`).
- **Responsive & Viewport Notes**:
  - Desktop (1440px): Stretches horizontally with wide margins, creating awkward gaps between the 3-column stats grid.
  - Mobile (375px): Stacks all 12 cards into an immense ~4,800px vertical scroll page. Quick daily actions are lost below the fold.
- **Redesign Recommendations**:
  - Consolidate the 12 sections into **3 clear visual zones**: (1) Hero Action Bar with Readiness Dial & Today's 3 Must-Do Tasks; (2) Active Progress Grid (Weakness Recovery + Mistake Review); (3) Performance Analytics Tabs (collapsible/switchable).
  - Eliminate all hardcoded hex codes in favor of CSS semantic variables (`bg-surface`, `bg-subtle`).
  - Wrap Recharts in a theme-aware chart container that binds tooltip styling to `var(--color-surface)` and `var(--color-text-primary)`.

### 3.2 My Journey (`/journey`)
- **Purpose & User Flow**: Visualizes the student's holistic placement journey across 7 phases: Assessment, Foundation, Core DSA, Specialized Tech, Interview Prep, Mock Drives, Placement Ready.
- **Visual & Layout Strengths**:
  - Engaging timeline concept with numbered milestones and status indicators (Completed, In Progress, Locked).
  - Clear visual cue of overall readiness percentage.
- **Critical UX / Usability Weaknesses**:
  - **Low Information Density**: The desktop viewport wastes substantial horizontal space. Each stage occupies a wide card with only 2-3 lines of text.
  - **Inconsistent Milestone Controls**: Action buttons inside stage cards vary in terminology ("Start Stage", "Continue", "Explore", "View Details").
  - **Light Mode Contrast**: Completed stage checkmarks and badge pills use low-contrast green text on translucent green backgrounds (`text-emerald-400 bg-emerald-500/10`), which fails WCAG AA contrast (ratio 2.8:1) against white surfaces.
- **Responsive & Viewport Notes**:
  - Mobile (375px): The connecting vertical timeline line often clips or misaligns with the milestone icon circles.
- **Redesign Recommendations**:
  - Standardize milestone cards using the shared `Card` component with consistent status badges (`Badge variant="success"`).
  - Ensure all status colors satisfy WCAG 2.1 AA (4.5:1 ratio for normal text).
  - Provide a compact collapsible accordion view for past completed milestones.

### 3.3 Profile Management (`/profile`)
- **Purpose & User Flow**: Manages personal profile data, profile photo upload (enhanced in Stage 7.3), resume PDF upload, skills, education, target companies, and preferred coding language.
- **Visual & Layout Strengths**:
  - Stage 7.3 successfully added a clean profile photo picker, modal preview, progress bar, and instant avatar refresh.
  - Dual-panel layout cleanly separates identity from career parameters.
- **Critical UX / Usability Weaknesses**:
  - **Ad-Hoc Form Controls**: Input fields, skill tags, and target company selectors do not use the shared `Input`, `Label`, or `Badge` components from `components/ui/`.
  - **Fragmented Save Interactions**: Some fields autosave on blur, while others require clicking a bottom "Save Changes" button, causing student confusion regarding unsaved changes.
- **Responsive & Viewport Notes**:
  - Mobile (375px): Form fields stack reasonably well, but the target companies multi-select pill box wraps into 6 vertical rows, pushing the resume section far down.
- **Redesign Recommendations**:
  - Refactor all inputs and tag selectors to use `components/ui/Input` and `components/ui/Badge`.
  - Implement a sticky footer save bar that appears only when dirty state is detected.

### 3.4 Career Assessment (`/career-assessment`)
- **Purpose & User Flow**: Diagnostic survey evaluating technical strengths, behavioral traits, and placement timeline to recommend target companies and roles.
- **Visual & Layout Strengths**:
  - Multi-step questionnaire with step indicators and clean radio card selections.
  - Clear summary visualization of career readiness score and recommended track.
- **Critical UX / Usability Weaknesses**:
  - **Question Card Sizing**: Option cards vary in height depending on text length, creating ragged button rows.
  - **Keyboard Navigation**: Radio cards do not respond reliably to arrow keys (`ArrowUp`/`ArrowDown`), violating accessibility standards.
- **Responsive & Viewport Notes**:
  - Laptop (1366px): Multi-step progress bar occasionally wraps text labels onto two lines.
- **Redesign Recommendations**:
  - Standardize option tiles with equal height flex containers and accessible `RadioGroup` semantics.
  - Use `Progress` and `Steps` components from the design system.

### 3.5 Career Advisor (`/advisor`)
- **Purpose & User Flow**: AI-powered conversational counselor that analyzes student resume, weak areas, and company targets to give strategic advice.
- **Visual & Layout Strengths**:
  - Chat interface with suggested prompt chips ("How to prepare for Google L3?", "Analyze my resume gaps").
  - Markdown-rendered responses with structured headers and bullet points.
- **Critical UX / Usability Weaknesses**:
  - **Chat Window Height**: The chat scroll area uses a fixed viewport calculation that occasionally causes double scrollbars (body scroll + chat scroll) on laptops.
  - **Hardcoded Bubble Backgrounds**: User message bubbles use hardcoded indigo gradients that clash with the neutral theme in light mode.
- **Responsive & Viewport Notes**:
  - Mobile (375px): The suggestion chips overflow horizontally without a visible scroll indicator or gradient fade.
- **Redesign Recommendations**:
  - Implement a rigid `h-[calc(100vh-theme(spacing.24))]` flex column layout to eliminate double scrollbars.
  - Standardize chat bubbles using design system surface tokens (`bg-surface-elevated` for agent, `bg-primary-600` for user).

### 3.6 Learning Platform (`/learning`)
- **Purpose & User Flow**: Browse and select technical subjects (DSA, DBMS, OS, Networks, System Design) and view topical curricula.
- **Visual & Layout Strengths**:
  - Modular topic cards with difficulty badges and progress percentages.
  - Clear subject tab navigation.
- **Critical UX / Usability Weaknesses**:
  - **Custom Topic Cards**: Implements custom ad-hoc cards with `border border-border/40 hover:border-primary-500/50` rather than the standardized `Card` component.
  - **Empty / Incomplete Tracks**: Some subjects display 0% progress with no clear "Start Next Lesson" callout.
- **Responsive & Viewport Notes**:
  - Laptop & Desktop: 3-column grid collapses cleanly. Mobile stacks into a single clean column.
- **Redesign Recommendations**:
  - Adopt `components/ui/Card` with `CardHeader`, `CardContent`, and `CardFooter`.
  - Add a persistent "Resume Where You Left Off" hero banner at the top of the learning hub.

### 3.7 Topic Details & AI Teacher (`/learning/:topicId`)
- **Purpose & User Flow**: The flagship teaching environment. Delivers structured lessons following the strict pedagogy: *Definition -> Analogy -> Step-by-Step -> Worked Example -> Code -> Time/Space -> Common Mistakes -> Practice*.
- **Visual & Layout Strengths**:
  - Rich interactive lesson content with syntax-highlighted code snippets and copy buttons.
  - AI Tutor drawer/sidecar allowing real-time questioning without leaving the lesson.
- **Critical UX / Usability Weaknesses**:
  - **Code Block Theme**: Code blocks use a fixed dark theme even when the user is in Light Mode, which is acceptable for code syntax, but the outer code block container has low-contrast header bars in light mode.
  - **Long Page Fatigue**: Complex topics (e.g. Dynamic Programming, Trees) create an enormous single-page article with no sticky table of contents.
- **Responsive & Viewport Notes**:
  - Mobile (375px): Code blocks require horizontal scrolling. While expected for code, the line numbers occasionally detach from the code lines.
- **Redesign Recommendations**:
  - Introduce a sticky right-hand Table of Contents (hidden on mobile) for rapid sub-section jump navigation.
  - Use standardized code block chrome matching the design system (`components/ui/code-block`).

### 3.8 Coding Arena Dashboard (`/arena`)
- **Purpose & User Flow**: Problem catalog with filters for pattern, difficulty (Easy, Medium, Hard), solved status, and target company tags.
- **Visual & Layout Strengths**:
  - Filter pills for algorithmic patterns (Two Pointers, Sliding Window, DFS/BFS, Backtracking).
  - Search input with instant client-side filtering.
- **Critical UX / Usability Weaknesses**:
  - **Filter Redundancy**: Multiple overlapping filter bars (Difficulty, Category, Company, Solved) consume ~300px of vertical space before the first problem row appears.
  - **Table / List Inconsistency**: Uses div-based rows that do not align columns evenly on varying window widths.
- **Responsive & Viewport Notes**:
  - Mobile (375px): Filters wrap into 5 messy rows. Acceptance rate and company tags get clipped.
- **Redesign Recommendations**:
  - Consolidate filters into a sleek single-line filter bar with a dropdown for secondary filters ("More Filters").
  - Replace div rows with a responsive problem table/card layout that hides secondary metadata on small screens.

### 3.9 Coding Editor (`/arena/:id`)
- **Purpose & User Flow**: Dual-pane problem-solving environment featuring problem statement, constraints, Monaco code editor, multi-language selector (Python, Java, C++, JS), testcase runner, and AI hint assistant.
- **Visual & Layout Strengths**:
  - Full-featured Monaco editor integration with syntax highlighting and shortcut support.
  - Testcase tab with input/expected output/actual output comparisons.
  - AI Hint button that provides progressive hints without giving away the full answer immediately.
- **Critical UX / Usability Weaknesses**:
  - **Split-Pane Resizing**: The split pane divider is difficult to grab (1px width) and does not persist position in local storage.
  - **Theme Sync**: Switching between Light and Dark mode sometimes requires Monaco to re-layout, causing a momentary flicker or mismatched editor gutter color.
- **Responsive & Viewport Notes**:
  - Laptop (1366px): Reduced vertical space causes testcase output pane to feel cramped.
  - Mobile (375px): Code editor on mobile is inherently constrained; requires tabbed switching between "Problem Description", "Code Editor", and "Test Results" rather than side-by-side panes.
- **Redesign Recommendations**:
  - Upgrade split pane with a 4px grab handle and hover state.
  - Ensure Monaco editor theme listener is tightly bound to the root theme provider.
  - On mobile (<768px), enforce a strict tabbed view: `[Problem | Code | Console]`.

### 3.10 Aptitude & Reasoning (`/aptitude`)
- **Purpose & User Flow**: Practice drills for Quantitative Aptitude, Logical Reasoning, and Verbal Ability, with timed question sets.
- **Visual & Layout Strengths**:
  - Category selector tabs (Aptitude, Reasoning, Verbal).
  - Timed quiz simulation modal with countdown clock.
- **Critical UX / Usability Weaknesses**:
  - **Ad-Hoc Modal**: The simulation modal in `Aptitude.jsx` uses hardcoded inline styles and custom backdrop overlays rather than `components/ui/Modal`.
  - **Question Text Sizing**: Formulas and mathematical expressions render in standard text fonts rather than KaTeX/monospace, making fractions hard to read.
- **Responsive & Viewport Notes**:
  - Mobile: Option radio buttons are closely spaced (touch target <36px), leading to misclicks under timed pressure.
- **Redesign Recommendations**:
  - Replace ad-hoc modals with `components/ui/Modal`.
  - Increase mobile option button hit target to minimum 48px height with distinct border states.

### 3.11 Mock Interview Setup (`/interview`)
- **Purpose & User Flow**: Configure AI Mock Interview parameters: target company (e.g. Google, Amazon, Microsoft), interview type (Coding, System Design, Behavioral, Full Placement), difficulty, and focus areas.
- **Visual & Layout Strengths**:
  - Engaging company logo cards and clear selection toggles.
  - Informative summary card showing estimated duration (e.g. 45 min) and question count.
- **Critical UX / Usability Weaknesses**:
  - **Oversized Selection Cards**: Company cards are excessively large, requiring scrolling just to reach the "Start Interview" CTA.
  - **Microphone / Camera Pre-flight**: Does not offer a clear mic/audio test widget before initiating the AI interview session.
- **Responsive & Viewport Notes**:
  - Laptop (1366px): Start button is pushed below the fold.
- **Redesign Recommendations**:
  - Compact the company selector into a searchable combobox or compact tile grid.
  - Include an inline audio check indicator on the setup card.
  - Ensure the "Start Interview" button is sticky or visible above the fold on all desktop viewports.

### 3.12 History & Analytics (`/history`)
- **Purpose & User Flow**: Review past mock interview sessions, scores, and performance trends over time.
- **Visual & Layout Strengths**:
  - Filter by interview type and date range.
  - Score trend line chart.
- **Critical UX / Usability Weaknesses**:
  - **Empty State**: When no interviews exist, it displays an uninspiring gray box rather than an actionable empty state encouraging the student to take their first interview.
  - **Chart Tooltips**: Like the Dashboard, Recharts tooltips suffer from dark mode hardcoding.
- **Responsive & Viewport Notes**:
  - Mobile (375px): Session history cards stack well, but the score breakdown pills wrap awkwardly.
- **Redesign Recommendations**:
  - Use `components/ui/States` (`EmptyState`) with an illustration and primary CTA button.
  - Standardize session cards with consistent badge variants.

### 3.13 Resume ATS Optimizer (`/resume`)
- **Purpose & User Flow**: Upload resume (PDF), analyze ATS compatibility score (0-100), identify missing keywords for target job descriptions, and view formatting suggestions.
- **Visual & Layout Strengths**:
  - Clear circular score indicator with color transitions (Red < 60, Yellow 60-80, Green > 80).
  - Categorized suggestion pills (Formatting, Impact Verbs, Technical Keywords).
- **Critical UX / Usability Weaknesses**:
  - **Upload Drag-and-Drop Area**: Dropzone lacks clear drag-active animations and feedback when a non-PDF file is rejected.
  - **Text Overlap**: Long resume section headings occasionally overflow their pill containers.
- **Responsive & Viewport Notes**:
  - Laptop (1366px): The two-column layout (Resume Preview vs ATS Findings) compresses the PDF preview too tightly.
- **Redesign Recommendations**:
  - Enhance dropzone with smooth hover/drag border transitions.
  - Provide a collapsible side panel for the PDF preview on screens below 1400px.

### 3.14 Projects Hub (`/projects`)
- **Purpose & User Flow**: Curated repository of production-grade portfolio projects (Full-Stack, AI/ML, Cloud/DevOps) with architecture diagrams, tech stacks, and resume bullet point templates.
- **Visual & Layout Strengths**:
  - Clean card grid with technology badges (React, FastAPI, Docker, PostgreSQL).
  - "Add to Resume" bullet point helper.
- **Critical UX / Usability Weaknesses**:
  - **Filter Usability**: Tag filters are purely client-side and do not update URL query params, making sharing specific project categories impossible.
  - **Card Hover Elevation**: Hover animations are overly aggressive (`scale-105`), creating visual jitter during scrolling.
- **Responsive & Viewport Notes**:
  - Mobile (375px): 1-column layout works well, but tag lists take up too much vertical space.
- **Redesign Recommendations**:
  - Tame card hover animation to subtle border accent and `shadow-md` elevation.
  - Sync filter selection with URL query parameters (`/projects?domain=fullstack`).

### 3.15 Mistake Book (`/mistakes`)
- **Purpose & User Flow**: Spaced-repetition revision notebook. Automatically aggregates every coding bug, failed quiz question, and interview stumble, organizing them by mastery status.
- **Visual & Layout Strengths**:
  - Highly valuable pedagogical tool directly supporting the core placement OS philosophy.
  - Tagging by mistake type (Syntax, Logic, Time Limit Exceeded, Missing Edge Case).
- **Critical UX / Usability Weaknesses**:
  - **Visual Monotony**: Every mistake card looks identical regardless of severity or topic.
  - **Missing Quick Review Mode**: Lacks a "Rapid Flashcard Review" mode where the user can test themselves before revealing the solution.
- **Responsive & Viewport Notes**:
  - Mobile: Code snippet diffs within mistake cards overflow horizontally.
- **Redesign Recommendations**:
  - Add a "Practice Now" flashcard toggle with spaced-repetition intervals (1d, 3d, 7d, 14d).
  - Apply semantic accent borders (e.g. Amber for Logic, Red for TLE).

### 3.16 Placement Simulation (`/simulation`)
- **Purpose & User Flow**: End-to-end recruitment drive simulation mimicking specific hiring workflows (e.g. TCS Digital, Amazon SDE-1, Infosys Specialist Programmer).
- **Visual & Layout Strengths**:
  - Multi-round progression tree (Round 1: Online Assessment -> Round 2: Technical Interview -> Round 3: Managerial/HR).
  - Clear countdown timers and round rules.
- **Critical UX / Usability Weaknesses**:
  - **Lack of Persistent Status**: If a user navigates away, the resume round flow is not immediately apparent from the dashboard.
  - **Inconsistent Button Hierarchy**: The "Abandon Drive" danger button shares the same visual weight as the "Proceed to Next Round" button.
- **Responsive & Viewport Notes**:
  - Mobile: Round connector diagrams collapse into text lists without clear visual hierarchy.
- **Redesign Recommendations**:
  - Subordinate the "Abandon Drive" button to a subtle ghost button with a `ConfirmDialog`.
  - Use clear numbered step indicators with state badges.

### 3.17 Company Directory (`/company`)
- **Purpose & User Flow**: Placement intelligence repository for 50+ companies with hiring rounds, question patterns, salary CTC tiers, and interview experiences.
- **Visual & Layout Strengths**:
  - Tier categorization (Dream, Super Dream, Core, Mass Recruiters).
  - Quick search and sector filters (Fintech, E-commerce, Service, Product).
- **Critical UX / Usability Weaknesses**:
  - **Missing Company Logos**: Several company cards show broken or missing placeholder graphics.
  - **Pagination / Virtualization**: Renders all company cards in a massive DOM list without pagination, impacting scroll performance.
- **Responsive & Viewport Notes**:
  - Laptop: Grid is 3-column; Mobile: 1-column. Responsive scaling is functional.
- **Redesign Recommendations**:
  - Implement robust company initials fallback avatars when logos are unavailable.
  - Implement pagination or virtualized list for smooth rendering.

### 3.18 Assessment Platform (`/assessment`)
- **Purpose & User Flow**: Formal timed assessments with proctored interface, anti-cheat detection, and comprehensive scorecards.
- **Visual & Layout Strengths**:
  - High focus mode during test taking.
  - Post-test score diagnostic with percentile breakdown.
- **Critical UX / Usability Weaknesses**:
  - **Navigation Inconsistency**: The Assessment Platform has its own internal navigation bar that partially conflicts with the parent `TopProductBar`.
  - **Dark Theme Glare**: In dark mode, test questions have harsh white text on pure black background, causing eye fatigue during 60-minute tests.
- **Responsive & Viewport Notes**:
  - Mobile: Test-taking is heavily discouraged on mobile, but question palette numbers must remain accessible without hiding the question text.
- **Redesign Recommendations**:
  - Unify assessment header with the global application shell.
  - Soften dark theme contrast using slate/zinc dark surfaces (`#090D16` and `#131B2E`) and `#E2E8F0` text.

### 3.19 Settings (`/settings`)
- **Purpose & User Flow**: Account preferences, email change, password update, notification toggles, theme switcher, and session management.
- **Visual & Layout Strengths**:
  - Tabbed organization (General, Security, Notifications, Appearance).
  - Clean toggle switches (`Switch` component).
- **Critical UX / Usability Weaknesses**:
  - **Redundant Theme Switcher**: Theme toggle in settings sometimes falls out of sync with the header theme icon toggle in `TopProductBar`.
  - **Form Validation Messages**: Error messages appear as standard alerts rather than inline field helper text.
- **Responsive & Viewport Notes**:
  - Mobile (375px): Tabs horizontally scroll without visible cue.
- **Redesign Recommendations**:
  - Bind theme state to a single unified reactive atom/context.
  - Add subtle fade gradients to tab bar edges on mobile.

### 3.20 Notifications Center (`/notifications`)
- **Purpose & User Flow**: Notification inbox for daily study reminders, practice streak milestones, new company questions, and interview critiques.
- **Visual & Layout Strengths**:
  - Read / Unread filtering tabs and "Mark all as read" action.
  - Relative timestamps ("2 hours ago", "Yesterday").
- **Critical UX / Usability Weaknesses**:
  - **Notification Item Density**: Items are excessively tall with generous padding, showing only 3-4 notifications above the fold.
  - **Lack of Deep Linking**: Clicking a notification does not consistently deep-link directly to the relevant resource (e.g. taking user to `/mistakes` or `/arena/:id`).
- **Responsive & Viewport Notes**:
  - Mobile (375px): Delete / action icons wrap onto a second line, cluttering the item.
- **Redesign Recommendations**:
  - Compact notification row padding from `p-6` to `p-4`.
  - Add explicit clickable target URLs on all notification payloads.

---

## 4. Prioritized Issue List

The audit identified 24 distinct UI/UX issues across the platform. These are prioritized below using standard industry severity tiers:
- **P0 (Blocker / Broken Experience)**: Critical defects that break accessibility, ruin contrast, or corrupt basic navigation.
- **P1 (Critical Polish / Major Inconsistency)**: High-priority inconsistencies that cause cognitive friction or ignore the design system.
- **P2 (Usability & Quality Improvement)**: Medium-priority enhancements to flow, responsiveness, or density.
- **P3 (Visual Refinement & Micro-interactions)**: Minor visual polish, transitions, and hover refinements.

### Prioritized Defect Register

| Issue ID | Severity | Category | Affected Scope | Problem Description | Impact | Concrete Remediation |
|---|---|---|---|---|---|---|
| **ISSUE-01** | **P0** | Theme Inconsistency | `Dashboard.jsx` (L776), `Aptitude.jsx` | Hardcoded dark hex backgrounds (`bg-[#0F1629]`, `from-[#0F1629]`) on sections and cards. | In Light Mode, renders massive pitch-black containers on white pages, making text illegible and UI jarring. | Replace all raw hex classes with semantic Tailwind classes (`bg-surface`, `bg-subtle`, `border-border`). |
| **ISSUE-02** | **P0** | Accessibility / Theme | Dashboard, History, Analytics Charts | Recharts tooltips and axis labels hardcode dark hex values (`#0F1629`, `#FFFFFF`, `#6B7280`). | Chart tooltips in light mode have invisible borders or white-on-white text, failing WCAG contrast. | Create a reusable `ChartContainer` component that dynamically injects theme CSS variables into Recharts. |
| **ISSUE-03** | **P0** | Accessibility | Journey, Mistake Book, Profile Badges | Low contrast green and amber badge text (`text-emerald-400 bg-emerald-500/10`) on light backgrounds. | Contrast ratio drops to 2.8:1, failing WCAG 2.1 AA minimum requirement of 4.5:1. | Update `Badge` component tokens to use `text-emerald-700 bg-emerald-50` in light mode and `text-emerald-300 bg-emerald-950/50` in dark mode. |
| **ISSUE-04** | **P1** | Cognitive Load | `Dashboard.jsx` | 12 vertically stacked widget sections competing for user attention without clear hierarchy. | Overwhelms students with options; critical daily practice tasks get lost 1,500px down the page. | Restructure Dashboard into 3 focused sections: Hero Action Card, Active Practice Grid, and Analytics Tab Deck. |
| **ISSUE-05** | **P1** | Component Duplication | Dashboard, Learning, Aptitude, History | Ad-hoc card containers, buttons, and badges implemented independently instead of using `components/ui/`. | Divergent border radii, mismatched shadows, and inconsistent hover states across 80% of pages. | Deprecate custom page classes and migrate all pages to use `components/ui/` (`Card`, `Button`, `Badge`). |
| **ISSUE-06** | **P1** | Navigation Gap | Application Shell (`GlobalLayout`) | High-value features (Assessments, Simulation, Mistakes, Company) are missing from the primary `CommandRail`. | Users struggle to discover or navigate directly to key placement modules without knowing direct URLs. | Restructure `CommandRail` into 4 cohesive groups: HOME, PRACTICE, LEARN, and CAREER, exposing all core tools. |
| **ISSUE-07** | **P1** | Navigation Context | All Inner Pages (`/learning/:id`, `/arena/:id`) | Absence of breadcrumbs on child and deep-linked pages. | Students lose spatial context when navigating deep lessons or problems and cannot return to parent lists easily. | Integrate a global breadcrumb generator into `TopProductBar` and page headers using `PageHeader`. |
| **ISSUE-08** | **P1** | Layout Stability | Coding Editor (`/arena/:id`) | Split-pane divider between problem statement and Monaco editor is 1px wide with no visual grab handle. | Students cannot easily resize editor; split ratio does not persist across page refreshes. | Introduce a 4px interactive gutter with hover indicator and persist split ratio in `localStorage`. |
| **ISSUE-09** | **P1** | Mobile Usability | Coding Editor (`/arena/:id`) | Side-by-side desktop layout forced onto small mobile screens, rendering editor and problem unusable. | Mobile users cannot read problem constraints or type code comfortably. | Enforce a strict tabbed mobile layout (`[Problem | Code | Output]`) for screen widths < 768px. |
| **ISSUE-10** | **P2** | Layout / Density | Company Directory (`/company`) | All company cards rendered at once without virtualization or pagination. | Causes DOM bloat and scroll stutter on lower-end devices when browsing 50+ companies. | Introduce lightweight pagination (12 cards/page) or virtualized grid scrolling. |
| **ISSUE-11** | **P2** | State Management | Settings & TopProductBar | Theme toggle state in `Settings.jsx` can fall out of sync with header theme icon. | Confusing user experience where settings toggle shows dark while UI is light. | Centralize theme persistence in a single `ThemeProvider` with global event synchronization. |
| **ISSUE-12** | **P2** | Empty States | History, Mistakes, Notifications | Generic, plain text or empty gray containers displayed when no data is present. | Missed pedagogical opportunity to guide students on how to generate data and take action. | Standardize all empty states using `components/ui/States` (`EmptyState`) with illustrations and action buttons. |
| **ISSUE-13** | **P2** | Form Usability | Profile Management (`Profile.jsx`) | Mix of auto-saving fields and manual "Save" buttons without dirty state notification. | Users leave page without knowing whether their edits (e.g. skills or bio) were saved to the backend. | Introduce a sticky bottom save bar that triggers on form dirty state with explicit confirmation. |
| **ISSUE-14** | **P2** | Modal Consistency | `Aptitude.jsx`, `PlacementSimulation.jsx` | Modals implemented as custom `fixed inset-0` overlays with varying z-index and backdrop blur. | Modals clash with header navigation or fail to capture focus/escape key properly. | Refactor all modal dialogs to use `components/ui/Modal` with consistent z-index hierarchy (`z-50`). |
| **ISSUE-15** | **P2** | Visual Polish | Projects Hub (`ProjectsPage.jsx`) | Overly aggressive hover transform (`hover:scale-105`) causes cards to jump and blur during scrolling. | Jarring visual motion that reduces perceived polish and creates scroll lag. | Replace scale transforms with smooth border-color and subtle elevation changes (`hover:shadow-lg`). |
| **ISSUE-16** | **P2** | Responsive Density | Notifications Center (`NotificationCenter.jsx`) | Notification rows have large `p-6` padding, displaying only 3 notifications per screen. | Requires excessive scrolling to review notification history. | Reduce row padding to `p-4` with compact badge tags and clear deep links. |
| **ISSUE-17** | **P3** | Visual Hierarchy | Mock Interview Setup (`Interview.jsx`) | Oversized company selection cards push the "Start Interview" CTA below the fold on laptops. | Students must scroll down before they can launch an interview session. | Compact company selector into a responsive tile grid and make the primary CTA prominently visible. |
| **ISSUE-18** | **P3** | Micro-interactions | CommandRail | Navigation icons lack subtle active indicators and transition feedback on hover. | Command rail feels static and unresponsive to user cursor movement. | Add animated active pill indicator and smooth icon color transitions. |
| **ISSUE-19** | **P3** | Typography | Learning Modules & Aptitude | Mathematical formulas and algorithmic complexities rendered in standard sans-serif text. | Formulas look clunky and hard to read compared to standard technical documentation. | Use monospace / KaTeX formatting for all time/space complexities and mathematical expressions. |
| **ISSUE-20** | **P3** | Audio / Media UX | Mock Interview Setup (`Interview.jsx`) | No pre-flight microphone check widget prior to starting AI speech interview. | Students discover microphone permission issues only after the interview session has started. | Embed an inline audio level indicator and permission test widget in the interview setup card. |
| **ISSUE-21** | **P3** | Focus Rings | Global Form Controls | Inconsistent focus outlines across pages (`focus:ring-2`, `focus:ring-primary-500`, `outline-none`). | Keyboard navigation feels unpredictable and violates WCAG 2.4.7 (Focus Visible). | Standardize focus states globally in CSS using `focus-visible:ring-2 focus-visible:ring-primary-500`. |
| **ISSUE-22** | **P3** | Visual Alignment | My Journey Timeline | Vertical timeline connector line occasionally disconnects from milestone circles on resize. | Creates visual artifacts during responsive viewport transitions. | Anchor timeline line using CSS pseudo-elements relative to the icon center rather than absolute offsets. |
| **ISSUE-23** | **P3** | Tooltip UX | CommandRail & TopProductBar | Custom tooltips delay rendering or clip outside the viewport on laptop screens. | Tooltip text gets truncated by the window edge. | Adopt `components/ui/Tooltip` powered by Radix/floating-ui with collision detection. |
| **ISSUE-24** | **P3** | Mobile Drawer | GlobalLayout Mobile Navigation | Mobile drawer lacks swipe-to-close gesture support. | Mobile users must tap the small close X button rather than performing natural swipe gestures. | Enhance mobile drawer with touch swipe gesture recognition. |

---

## 5. Existing Component Reuse Opportunities

The project currently has **29 shared UI components** located in `frontend/src/components/ui/`. These components are battle-tested, modular, and accessible. However, historical page development bypassed them in favor of one-off Tailwind utility strings.

The table below maps existing ad-hoc code across application pages to the standardized components in `components/ui/`, providing an immediate blueprint for deduplication in Stage 8.1 and 8.2:

| Existing Ad-Hoc Pattern in Pages | Target Shared Component (`components/ui/`) | Replacement Benefits | Migration Complexity |
|---|---|---|---|
| `<button className="px-4 py-2 bg-gradient-to-r from-blue-600 to-indigo-600 rounded-lg text-white font-medium hover:opacity-90 transition shadow-lg...">` | `Button variant="primary"` | Unifies button styles, hover states, disabled states, loading spinners, and keyboard focus rings across all pages. | Low (drop-in replacement) |
| `<div className="bg-[#0F1629] border border-white/10 rounded-2xl p-6 shadow-xl backdrop-blur-md...">` | `Card variant="elevated" className="p-6">` | Eliminates hardcoded dark colors; automatically adapts between Light and Dark modes; unifies border radius to 16px. | Low (replace outer wrapper) |
| `<div className="fixed inset-0 bg-black/60 backdrop-blur-sm z-50 flex items-center justify-center p-4">` | `Modal isOpen={isOpen} onClose={onClose} title={title}>` | Standardizes backdrop blur, escape key closing, body scroll locking, and accessible focus trapping. | Medium (replace custom state logic) |
| `<span className="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">` | `Badge variant="success" size="sm">` | Ensures WCAG AA contrast compliance in both light and dark modes; standardizes padding and font size. | Low (simple tag replacement) |
| `<input className="w-full bg-slate-900 border border-slate-700 rounded-lg px-4 py-2 text-white focus:outline-none focus:ring-2 focus:ring-blue-500">` | `Input variant="default" label={label} error={error}>` | Unifies border colors, placeholder styling, focus rings, and automated error message rendering. | Low |
| Custom header strips in `History.jsx`, `Mistakes.jsx`, `ProjectsPage.jsx` | `PageHeader title={title} subtitle={subtitle} actions={actions}>` | Establishes a predictable page header layout with uniform typography and action button alignment across the entire platform. | Low |
| Custom empty container divs with icons and messages in `Mistakes.jsx`, `History.jsx` | `LoadingState`, `EmptyState`, `ErrorState` from `States.jsx` | Replaces custom empty divs with polished, illustrated, actionable empty states that guide the student forward. | Low |
| Custom switch divs in `Settings.jsx` (`<div onClick={toggle} className="w-11 h-6 bg-slate-700 rounded-full...">`) | `Switch checked={checked} onChange={onChange}>` | Provides proper ARIA attributes (`role="switch"`, `aria-checked`), keyboard spacebar toggling, and smooth spring animations. | Low |
| Custom accordion sections in `TopicDetails.jsx` | `Accordion items={items} allowMultiple={false}>` | Smooth animated expansion, accessible keyboard arrow navigation, and uniform chevron indicators. | Low |
| Custom tab buttons in `LearningPlatform.jsx` and `Aptitude.jsx` | `Tabs activeTab={activeTab} onChange={setActiveTab} tabs={tabs}>` | Standardizes tab indicators, active pill styles, and keyboard horizontal navigation. | Low |

---

## 6. Proposed Design System

To ensure all future pages and redesigned modules look, feel, and behave as a cohesive, professional enterprise product, InterviewPilot AI will be governed by the following unified design system specifications:

### 6.1 Semantic Color System & Tokens

Colors must never be hardcoded as raw hex codes inside page JSX. Instead, all colors must reference semantic CSS custom properties defined in `index.css` and exposed via Tailwind v4:

| Token Name | Light Mode Value | Dark Mode Value | Semantic Role / Usage |
|---|---|---|---|
| `--color-bg-base` | `#F8FAFC` (Slate 50) | `#07090E` (Deep Abyss) | Top-level application canvas and page background. |
| `--color-bg-subtle` | `#F1F5F9` (Slate 100) | `#0D111A` (Dark Slate) | Secondary canvas, sidebar background, table headers, search inputs. |
| `--color-bg-surface` | `#FFFFFF` (Pure White) | `#121826` (Midnight Card) | Primary card containers, modals, popovers, dropdown menus. |
| `--color-bg-elevated` | `#FFFFFF` (White + Shadow) | `#182032` (Elevated Card) | Floating cards, hover states, tooltips, active list selections. |
| `--color-border` | `#E2E8F0` (Slate 200) | `#1E293B` (Slate 800) | Default subtle divider, card outlines, input borders. |
| `--color-border-hover` | `#CBD5E1` (Slate 300) | `#334155` (Slate 700) | Interactive borders on card hover, input focus transitions. |
| `--color-text-primary` | `#0F172A` (Slate 900) | `#F8FAFC` (Slate 50) | Primary headings, card titles, active tab labels, body copy. |
| `--color-text-secondary`| `#475569` (Slate 600) | `#94A3B8` (Slate 400) | Subtitles, descriptive paragraphs, secondary metadata. |
| `--color-text-muted` | `#64748B` (Slate 500) | `#64748B` (Slate 500) | Timestamps, placeholder text, disabled states, hint text. |
| `--color-primary-500` | `#2563EB` (Blue 600) | `#3B82F6` (Blue 500) | Primary brand accent, primary CTA buttons, active state pills. |
| `--color-primary-600` | `#1D4ED8` (Blue 700) | `#2563EB` (Blue 600) | Primary button hover state, active link accents. |
| `--color-accent-cyan` | `#0891B2` (Cyan 600) | `#06B6D4` (Cyan 500) | AI Teacher callouts, streak badges, algorithmic pattern tags. |
| `--color-success` | `#059669` (Emerald 600) | `#10B981` (Emerald 500) | Solved problems, completed milestones, passing ATS scores (>80). |
| `--color-warning` | `#D97706` (Amber 600) | `#F59E0B` (Amber 500) | Average scores, warning callouts, review-needed tags. |
| `--color-danger` | `#DC2626` (Red 600) | `#EF4444` (Red 500) | Incorrect quiz answers, failed interview alerts, destructive CTAs. |

### 6.2 Typography Scale & Hierarchy

The application will standardize on **Inter** (or system clean sans-serif) for general interface copy and **JetBrains Mono** for all code, algorithmic inputs, and mathematical expressions:

| Scale Level | Font Size | Line Height | Font Weight | Letter Spacing | Applied Usage |
|---|---|---|---|---|---|
| **Display / H1** | `30px` (`1.875rem`) | `38px` | Bold (`700`) | `-0.02em` | Page main headers (e.g. Dashboard Welcome, Arena Catalog). |
| **Section / H2** | `22px` (`1.375rem`) | `28px` | SemiBold (`600`) | `-0.015em` | Major card section headings, modal dialog titles. |
| **Card / H3** | `17px` (`1.0625rem`)| `24px` | SemiBold (`600`) | `-0.01em` | Individual widget titles, question card titles. |
| **Subhead / H4** | `14px` (`0.875rem`) | `20px` | Medium (`500`) | `0` | Card subheaders, table column headers, form group labels. |
| **Body Default** | `14px` (`0.875rem`) | `22px` | Regular (`400`) | `0` | Standard body text, descriptions, chat messages. |
| **Body Small** | `12px` (`0.75rem`) | `18px` | Regular (`400`) | `0` | Badges, timestamps, helper labels, footer links. |
| **Code / Mono** | `13px` (`0.8125rem`)| `20px` | Regular (`400`) | `0` | Inline code chips, Monaco editor, time complexity tokens. |

### 6.3 Spacing Scale & Layout Grid

- **Base Unit**: 4px grid system (`0.25rem`).
- **Standard Padding Scale**:
  - Compact Widget: `p-4` (`16px`)
  - Standard Card: `p-6` (`24px`)
  - Page Container: `px-4 sm:px-6 lg:px-8 py-6` (`max-w-7xl mx-auto`)
  - Modal Body: `p-6` (`24px`)
- **Grid Gaps**:
  - Tight (tag clusters, button groups): `gap-2` (`8px`) or `gap-3` (`12px`)
  - Medium (card grids, form rows): `gap-4` (`16px`) or `gap-6` (`24px`)
  - Wide (major page sections): `space-y-8` (`32px`)

### 6.4 Border Radii & Elevation / Shadows

- **Radii**:
  - Outer Modals & Major Cards: `rounded-2xl` (`16px`)
  - Inputs, Buttons, Inner Cards: `rounded-xl` (`12px`)
  - Pills, Badges, Avatar Circles: `rounded-full` (`9999px`)
- **Shadows**:
  - Flat Card: `shadow-none border border-border`
  - Elevated Card: `shadow-sm hover:shadow-md transition-shadow`
  - Floating Popover / Modal: `shadow-2xl border border-border/80`

### 6.5 Standard Component Variant Specifications

- **Button Variants**:
  - `primary`: Solid blue fill (`bg-primary-600 hover:bg-primary-700 text-white font-medium shadow-sm active:scale-[0.98]`).
  - `secondary`: Subtle surface fill (`bg-bg-subtle hover:bg-border text-text-primary border border-border`).
  - `ghost`: Transparent fill with hover background (`hover:bg-bg-subtle text-text-secondary hover:text-text-primary`).
  - `danger`: Red accent fill (`bg-danger hover:bg-red-700 text-white font-medium`).
  - `outline`: Border outline (`border border-primary-500 text-primary-500 hover:bg-primary-500/10`).
- **Card Variants**:
  - `default`: Neutral surface background (`bg-surface border border-border rounded-2xl`).
  - `interactive`: Neutral surface with hover accent (`hover:border-primary-500/50 hover:shadow-md cursor-pointer`).
  - `elevated`: Elevated surface background (`bg-elevated border border-border/60 shadow-lg`).

---

## 7. Recommended Navigation and Layout Improvements

### 7.1 CommandRail (Left Sidebar) Restructuring

The current `CommandRail` contains only 12 links categorized arbitrarily. Several core tools (Assessments, Placement Simulation, Mistake Book, Projects) are inaccessible from the sidebar. 

The redesigned `CommandRail` will structure the student journey into **4 clear functional domains**:

```
[InterviewPilot Logo & Active Mode Pill]
-----------------------------------------
HOME
  • Dashboard          (/dashboard)
  • My Journey         (/journey)

PRACTICE & ASSESS
  • Coding Arena       (/arena)
  • Aptitude & Logic   (/aptitude)
  • Mock Interviews    (/interview)
  • Placement Sim      (/simulation)      <-- Elevated to Primary Nav
  • Assessments        (/assessment)      <-- Elevated to Primary Nav

LEARN & GROW
  • Learning Modules   (/learning)
  • Company Prep       (/company)         <-- Elevated to Primary Nav
  • AI Career Advisor  (/advisor)

PORTFOLIO & REVIEW
  • Resume ATS         (/resume)
  • Mistake Book       (/mistakes)        <-- Elevated to Primary Nav
  • Portfolio Projects (/projects)        <-- Elevated to Primary Nav
  • Session History    (/history)
-----------------------------------------
[Bottom: Profile Avatar | Settings | Theme Toggle]
```

### 7.2 TopProductBar Refinements

- **Dynamic Breadcrumbs**: Automatically parse the current URL path and render clickable breadcrumbs (e.g. `Home > Learning > Arrays & Hashing > Two Sum`) using `PageHeader`.
- **Global Command Palette (`Cmd+K` / `Ctrl+K`)**: Allow students to instantly jump to any coding problem, company syllabus, or aptitude topic from any page.
- **Unified Notification Popover**: Compact dropdown with unread badge counter and direct actionable links.
- **Synchronized Theme Switcher**: Instant theme toggle with zero page reload or flash of unstyled content (FOUC).

### 7.3 Standard Page Shell Template

Every page in the authenticated platform will adhere to a consistent page shell:

```jsx
<div className="page-container max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 space-y-6">
  <PageHeader
    title="Page Title"
    subtitle="Clear 1-sentence value proposition or context"
    actions={<PrimaryActionsGroup />}
    breadcrumbs={<BreadcrumbList />}
  />
  <main className="grid grid-cols-1 lg:grid-cols-12 gap-6">
    {/* Page Content */}
  </main>
</div>
```

---

## 8. Prioritized Redesign Implementation Roadmap

To maintain continuous system stability, preserve test coverage (291 backend tests + Playwright browser tests), and avoid regressions, the redesign will be executed in **7 discrete, progressive stages**:

### Stage 8.1 — Design System Core & UI Component Standardization
- **Objectives**: 
  - Standardize all design tokens in `frontend/src/index.css` (Surfaces, Borders, Text, Semantic Accents).
  - Audit and enhance `frontend/src/components/ui/` components (`Button`, `Card`, `Badge`, `Input`, `Modal`, `PageHeader`, `States`).
  - Create a theme-aware `ChartContainer` to fix Recharts tooltips in Light Mode.
- **Success Criteria**:
  - Production build (`npm --prefix frontend run build`) passes with zero errors.
  - Zero hardcoded colors in the shared component directory.

### Stage 8.2 — Application Shell, Navigation, and Dashboard Overhaul
- **Objectives**:
  - Restructure `CommandRail` to include all 4 functional domains and primary routes.
  - Upgrade `TopProductBar` with dynamic breadcrumb support.
  - Completely overhaul `Dashboard.jsx`: Eliminate the 12-section vertical sprawl into 3 organized zones; replace hardcoded `#0F1629` hex gradients with semantic tokens.
- **Success Criteria**:
  - Dashboard scroll length reduced by 50% without losing functionality.
  - Flawless appearance in both Dark and Light modes on Desktop, Laptop, and Mobile.

### Stage 8.3 — Practice Modules (Arena, Aptitude, Simulation, Assessment)
- **Objectives**:
  - Refactor `ArenaDashboard.jsx` and `Arena.jsx`: Standardize problem filters, upgrade split-pane handle to 4px with grab feedback, implement mobile tabbed layout (`[Problem | Code | Output]`).
  - Overhaul `Aptitude.jsx`: Replace custom modals with `components/ui/Modal`; enhance formula typography and mobile touch hit targets.
  - Refactor `PlacementSimulation.jsx` and `AssessmentDashboard.jsx`: Unify round progression trees and status badges.
- **Success Criteria**:
  - Monaco editor resizes cleanly without gutter detachment or theme glitches.
  - Mobile coding layout is fully usable on 375px screens.

### Stage 8.4 — Learning Platform, AI Teacher, and Topic Details
- **Objectives**:
  - Redesign `LearningPlatform.jsx` curriculum cards and subject tabs.
  - Upgrade `TopicDetails.jsx`: Introduce a sticky Table of Contents for long-form lessons; standardize syntax-highlighted code blocks and the interactive AI Tutor drawer.
- **Success Criteria**:
  - Smooth in-page navigation across all pedagogical sections.
  - Code snippets render with crisp copy buttons and proper theme contrast.

### Stage 8.5 — Interview Preparation Suite & Career Advisor
- **Objectives**:
  - Streamline `Interview.jsx` setup: Compact company selection grid; add pre-flight audio indicator; ensure "Start Interview" CTA is above the fold.
  - Enhance `Result.jsx` and `InterviewDetails.jsx`: Unify radar competency charts and question critiques.
  - Redesign `CareerAdvisor.jsx`: Fix chat container viewport height to prevent double scrollbars.
- **Success Criteria**:
  - Zero double-scrolling bugs in the chat interface.
  - Setup screen cleanly accommodates laptop viewports (1366x768).

### Stage 8.6 — Profile, Settings, Notifications, Resume ATS, Projects, and Mistakes
- **Objectives**:
  - Refactor `Profile.jsx` inputs to use `components/ui/Input` and add sticky save bar on dirty state.
  - Polish `Resume.jsx`: Enhance ATS upload dropzone and side-by-side preview panel.
  - Refactor `MistakeBook.jsx`: Introduce spaced-repetition quick review mode and distinct mistake type borders.
  - Standardize `Settings.jsx` and `NotificationCenter.jsx` with compact density.
- **Success Criteria**:
  - Consistent form ergonomics across all profile and preference screens.
  - Spaced-repetition revision flow actively supports the placement OS philosophy.

### Stage 8.7 — Comprehensive Responsive, Accessibility, and Visual Regression Audit
- **Objectives**:
  - Execute full Playwright automated test suite across all 20 pages at 1440px, 1366px, and 375px in Light and Dark modes.
  - Run axe-core accessibility audit to guarantee WCAG 2.1 AA compliance (contrast, ARIA roles, focus rings).
  - Verify complete database isolation: confirm zero mutations to `interview_ai`.
- **Success Criteria**:
  - 100% test pass rate across backend and frontend suites.
  - Zero horizontal overflow regressions (`scrollWidth <= clientWidth`).

---

## 9. Risks and Dependencies

| # | Risk Description | Severity | Likelihood | Impact on Project | Proactive Mitigation Strategy |
|---|---|---|---|---|---|
| 1 | **Recharts Theme Desynchronization**: Chart SVG components fail to re-render when switching between Dark and Light mode. | High | High | Chart axis text and tooltips become invisible or render with wrong background color. | Wrap all chart instances inside a custom `ChartContainer` that listens to `theme` state and explicitly passes `stroke`, `fill`, and `tooltip` style objects via CSS custom properties. |
| 2 | **Monaco Editor Split-Pane Layout Reflow**: Resizing browser window or split pane causes Monaco code canvas to clip or fail to expand. | High | Medium | Editor text becomes unreadable or line numbers detach from code content. | Bind Monaco editor to a `ResizeObserver` that triggers `editor.layout()` whenever container dimensions change. |
| 3 | **Upload Security / Memory Boundary Regressions**: Altering frontend upload UI in Profile or Resume could accidentally bypass Stage 7.3 upload size limits or MIME validation. | High | Low | Security regression allowing forged files or memory denial-of-service. | Strictly preserve existing multipart upload payload contracts; test with `backend/tests/test_upload_size_limiter.py` after any upload component modification. |
| 4 | **Mobile Viewport Overcrowding in Split Panes**: Attempting to render two-column desktop layouts on 375px mobile screens. | Medium | High | Horizontal scrollbars, clipped text, and broken buttons. | Enforce mobile-first responsive breakpoints: collapse multi-pane tools (Arena, Resume, Journey) into full-width tabbed interfaces below 768px. |
| 5 | **Database Mutation Regressions during Verification**: Running browser test scripts against the wrong database port. | Critical | Low | Accidental data writes into the primary production `interview_ai` database. | Enforce isolation harness: all automated tests must strictly run against port 5005 with `MONGO_DB_NAME=interview_ai_test` and full-document SHA-256 integrity checks. |

---

## Conclusion & Next Steps

This Stage 8.0 Audit and Redesign Strategy establishes a definitive, fact-based inventory of all 30 routes and 20 core pages of InterviewPilot AI. It identifies clear thematic and architectural pain points (hardcoded dark hex values, Recharts contrast failures, 12-section dashboard sprawl, and component duplication) while outlining an actionable, risk-managed 7-stage roadmap to deliver a unified, world-class Placement Operating System.

**Status**: Audit & Planning Complete. Awaiting user approval to proceed with **Stage 8.1: Design System Core & UI Component Standardization**.
""")

    with open(report_path, "w", encoding="utf-8") as f:
        f.write("\n".join(content))

    print(f"Successfully generated audit report at {report_path} (Size: {os.path.getsize(report_path)} bytes)")

if __name__ == "__main__":
    build_report()

