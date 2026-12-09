# Checklist   (✅ verified · 🟡 built, not verified · ⬜ pending)

## Stage 1 – Foundation
- ✅ Project architecture / package layout
- ✅ Desktop shell + sidebar navigation (9 sections, Ctrl+1..9)
- ✅ SQLite database, full schema, Alembic migration 0001
- ✅ Models match migration (no autogenerate drift)
- ✅ Foreign keys enforced, cascade delete per goal
- ✅ Pre-migration backup of outdated DB
- ✅ Settings persistence (theme, last page, window geometry)
- ✅ Dark/light theme switch, persisted across restart
- ✅ Rotating logs + uncaught-exception handler
- 🟡 Global exception dialog (needs manual trigger on Windows)
- 🟡 Window geometry restore on real display

## Stage 2 – Activity Management & Workspaces
- ✅ Domain enums: categories (8), statuses (4), priorities (3), goal types (5)
- ✅ domain.timeutil: to_utc_naive/from_utc_naive, date_to_utc_range
- ✅ domain.recurrence: presets (none/daily/weekdays/weekly/monthly), next_occurrence() preserving wall time, monthly end-of-month clamp
- ✅ GoalService: list (with archived), get, create, update, archive/restore, delete (cascade), validation (name, type, daily_hours 0-16)
- ✅ SyllabusService: Subject CRUD, Topic CRUD (nested, parent_id), tree(goal_id), goal isolation (reject cross-goal subject/parent)
- ✅ ActivityService: create/update/delete/get/list with filters (status, category, subject, search), set_status, reschedule (postponed_count on later move), recurrence (create next on complete/skip, no duplicates on re-toggle, requires date, stop on "")
- ✅ Topic progress sync: follows learning/problems/assignment/project activities; all completed→completed, some started→in_progress, reopen→not_started; skipped not counted; revision/mock_test/interview/personal never reopen completed topic; sync on create/update/status change/topic change/delete
- ✅ ProgressService: per-subject %, overall goal %, today summary (done/pending/planned min), activity counts, streak (consecutive local days with completed activity, ending today/yesterday), upcoming (next pending by due date)
- ✅ AppContext: QObject with db, settings, all services, current_goal_id (persisted in settings, fallback to first active), `changed` signal, `navigate_requested(str)`, set_current_goal(), notify()
- ✅ My Syllabi/Goals page: goal list (New, Edit, Archive/Restore, Delete with confirm, show archived), syllabus tree (Add Subject, Add Topic/Subtopic, Edit, Delete), columns (difficulty, importance, est.hours, status, progress), selecting goal sets active goal
- ✅ My Activities page: List view (table with search/status/category/subject filters, double-click edit, right-click menu: edit/status/reschedule/delete, overdue in red), Kanban view (4 columns by status, drag card→status change via deferred DB update + rebuild), ActivityDialog (title, subject→topic filter, category, priority, status, due, scheduled, est.min, repeat, notes, validation)
- ✅ Dashboard: real data only (goal name + days to deadline, today done/pending/planned/streak, overall % + subject progress bars, upcoming list), empty state with Create Goal button when no goal
- ✅ QSS extended: tables, trees, lists, inputs, progress bars, menus, kanban cards (both dark/light themes)
- ✅ Active goal combo in sidebar: stays in sync with goal list and page selection
- ✅ Tests: 47 new tests (domain, services CRUD/validation, goal isolation, cascade delete, topic-progress rules, reschedule/postponement, recurrence including no-duplicates and monthly clamp, today/streak/upcoming numbers, UI pages populate from DB, goal switcher/list sync, kanban move changes status, dialogs return valid values, active goal persists across restart, dashboard shows real numbers); all 66 tests pass (19 Stage 1 + 47 Stage 2)
- ✅ Persistence verified: headless app startup twice with temporary STUDYPLANNER_HOME confirms data and active goal persist across restarts

## Stages 3–8
- ⬜ AI integration (OmniRoute client, keyring API key, configurable base URL, model discovery via GET /v1/models, syllabus parsing + roadmap via POST /v1/chat/completions)
- ⬜ Planner & replanning
- ⬜ Calendar & Google sync
- ⬜ Focus timer
- ⬜ Analytics
- ⬜ Packaging (.exe, Windows)