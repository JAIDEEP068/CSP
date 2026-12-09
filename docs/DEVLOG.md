# Development Log

## Stage 1 – Foundation (2026-12-08)
**Built:** package layout; QtWidgets shell with 9-item sidebar (Ctrl+1..9); dark/light QSS themes; SQLite + SQLAlchemy 2.0
schema for the whole app (15 tables) with Alembic migration `0001` and automatic pre-migration backup; settings service
(theme, last page, window geometry persisted); rotating file logging + global exception handler; Settings page.

**Decisions**
- All stored datetimes are naive UTC; UI converts to local time. Revisit for recurring events in Stage 5.
- Schema for later stages is created now so Stage 2+ need no churn in `0001`; later changes go in new migrations.
- Later-stage pages are labelled "Arrives in Stage N" rather than faked.
- Secrets (API key, OAuth tokens) never go in the DB; Stage 3 uses `keyring`.

**Known limitations**
- Verified headless (Qt offscreen, Linux). Windows-only behaviour (toasts, Credential Manager, .exe) is untested until Stage 8 on Windows.
- Offscreen Qt restores window *width* incorrectly (reproduced with a bare QMainWindow, so not an app bug); confirm on Windows.
- Combo-box drop-down arrow styling is basic; polish later.
- No icons yet in the sidebar.

## Stage 2 – Activity Management & Workspaces (2026-12-09)
**Built:** Domain enums (categories, statuses, priorities, goal types), timeutil (UTC ↔ local), recurrence presets + next_occurrence();
GoalService (CRUD, archive/restore, delete with cascade), SyllabusService (subjects, nested topics, tree, goal isolation),
ActivityService (CRUD, filters, status transitions, reschedule with postponed_count, recurrence with no-duplicate creation,
topic progress sync for learning/problem/assignment/project categories),
ProgressService (per-subject %, overall %, today summary, streak, upcoming);
AppContext QObject (holds DB, settings, services, current_goal_id persisted in settings, changed/navigate_requested signals);
My Syllabi/Goals page (goal list with New/Edit/Archive/Delete, syllabus tree with Add Subject/Topic/Subtopic/Edit/Delete,
columns: difficulty/importance/est.hours/status/progress, goal selector sets active goal);
My Activities page (List view: table with search/status/category/subject filters, double-click edit, right-click menu,
overdue in red; Kanban view: 4 columns by status, drag-and-drop changes status via deferred DB update);
ActivityDialog (title, subject→topic filter, category, priority, status, due/scheduled, est.minutes, repeat, notes);
Dashboard with real data (goal name + days to deadline, today done/pending/planned/streak, overall % + subject bars, upcoming list);
QSS extended for tables, trees, lists, inputs, progress bars, menus, kanban cards in both themes;
Active goal combo in sidebar stays in sync with goal list and page selection.

**Decisions**
- Topic progress sync only for categories: learning, problems, assignment, project. Revision, mock_test, interview, personal never reopen completed topic.
- Recurrence creates next occurrence exactly once on complete/skip; setting repeat to "" stops series; monthly clamps to month-end.
- Drag-and-drop in Kanban defers with QTimer.singleShot(0) to update DB then rebuild from DB (no Qt item moving).
- Current goal persisted in settings key "current_goal_id"; falls back to first active goal on startup.
- All 19 Stage 1 tests + 47 new tests pass (66 total).

**Known limitations**
- Calendar view of activities deferred to Stage 5.
- No icons in sidebar/tree/list yet.
- Window geometry restore on real display still untested (offscreen width bug).