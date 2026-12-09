"""Tests for GoalService, SyllabusService, ActivityService, ProgressService."""
from __future__ import annotations

from datetime import date, datetime, timedelta

import pytest

from studyplanner.app.context import AppContext
from studyplanner.db.session import Database
from studyplanner.domain.enums import Category, Status, Priority
from studyplanner.domain.recurrence import RecurrencePreset
from studyplanner.domain.timeutil import to_utc_naive, from_utc_naive
from studyplanner.services.goal_service import GoalService, GoalValidationError
from studyplanner.services.syllabus_service import SyllabusService, SyllabusValidationError
from studyplanner.services.activity_service import ActivityService, ActivityValidationError
from studyplanner.services.progress_service import ProgressService


def create_test_context(paths) -> AppContext:
    from studyplanner.db.migrate import upgrade_to_head
    from studyplanner.services.settings_service import SettingsService
    upgrade_to_head(paths.db_file, paths.backup_dir)
    db = Database(paths.db_file)
    settings = SettingsService(db)
    return AppContext(db, settings, paths)


class TestGoalService:
    def test_create_and_list(self, paths):
        ctx = create_test_context(paths)
        goal = ctx.goals.create("GATE ME 2027", goal_type="exam", daily_hours=3.0)
        assert goal.id is not None
        assert goal.name == "GATE ME 2027"
        assert goal.type == "exam"
        assert goal.daily_hours == 3.0
        assert goal.status == "active"

        goals = ctx.goals.list()
        assert len(goals) == 1
        assert goals[0].id == goal.id

    def test_create_validation(self, paths):
        ctx = create_test_context(paths)
        with pytest.raises(GoalValidationError):
            ctx.goals.create("")  # empty name
        with pytest.raises(GoalValidationError):
            ctx.goals.create("Test", goal_type="invalid")
        with pytest.raises(GoalValidationError):
            ctx.goals.create("Test", daily_hours=-1)
        with pytest.raises(GoalValidationError):
            ctx.goals.create("Test", daily_hours=17)

    def test_update(self, paths):
        ctx = create_test_context(paths)
        goal = ctx.goals.create("Original", goal_type="custom")
        updated = ctx.goals.update(goal.id, name="Updated", daily_hours=4.0)
        assert updated.name == "Updated"
        assert updated.daily_hours == 4.0

    def test_archive_restore(self, paths):
        ctx = create_test_context(paths)
        goal = ctx.goals.create("Test")
        archived = ctx.goals.archive(goal.id)
        assert archived.status == "archived"
        assert len(ctx.goals.list(include_archived=False)) == 0
        assert len(ctx.goals.list(include_archived=True)) == 1
        restored = ctx.goals.restore(goal.id)
        assert restored.status == "active"

    def test_delete_cascades(self, paths):
        ctx = create_test_context(paths)
        goal = ctx.goals.create("Test")
        # Add subject, topic, activity
        sub = ctx.syllabus.create_subject(goal.id, "Physics")
        topic = ctx.syllabus.create_topic(goal.id, sub.id, "Mechanics")
        ctx.activities.create(goal.id, "Study", topic_id=topic.id)
        ctx.goals.delete(goal.id)
        # All should be gone
        assert len(ctx.goals.list(include_archived=True)) == 0
        assert len(ctx.syllabus.list_subjects(goal.id)) == 0
        assert len(ctx.activities.list(goal.id)) == 0


class TestSyllabusService:
    def test_subject_crud(self, paths):
        ctx = create_test_context(paths)
        goal = ctx.goals.create("Test")
        sub = ctx.syllabus.create_subject(goal.id, "Physics", weight=2.0, color="#ff0000")
        assert sub.id is not None
        assert sub.name == "Physics"
        assert sub.weight == 2.0
        assert sub.color == "#ff0000"

        subjects = ctx.syllabus.list_subjects(goal.id)
        assert len(subjects) == 1

        updated = ctx.syllabus.update_subject(sub.id, name="Chemistry")
        assert updated.name == "Chemistry"

        ctx.syllabus.delete_subject(sub.id)
        assert len(ctx.syllabus.list_subjects(goal.id)) == 0

    def test_topic_crud(self, paths):
        ctx = create_test_context(paths)
        goal = ctx.goals.create("Test")
        sub = ctx.syllabus.create_subject(goal.id, "Physics")
        topic = ctx.syllabus.create_topic(goal.id, sub.id, "Mechanics", difficulty=4, importance=5, est_hours=3.0)
        assert topic.id is not None
        assert topic.difficulty == 4
        assert topic.importance == 5
        assert topic.est_hours == 3.0

        # Subtopic
        subtopic = ctx.syllabus.create_topic(goal.id, sub.id, "Kinematics", parent_id=topic.id)
        assert subtopic.parent_id == topic.id

        topics = ctx.syllabus.list_topics(goal.id, sub.id)
        assert len(topics) == 2

        updated = ctx.syllabus.update_topic(topic.id, difficulty=3)
        assert updated.difficulty == 3

        ctx.syllabus.delete_topic(subtopic.id)
        topics = ctx.syllabus.list_topics(goal.id, sub.id)
        assert len(topics) == 1

    def test_goal_isolation(self, paths):
        ctx = create_test_context(paths)
        goal1 = ctx.goals.create("Goal 1")
        goal2 = ctx.goals.create("Goal 2")
        sub1 = ctx.syllabus.create_subject(goal1.id, "Physics")
        
        # Cannot create topic in goal2 with subject from goal1
        with pytest.raises(SyllabusValidationError):
            ctx.syllabus.create_topic(goal2.id, sub1.id, "Mechanics")
        
        # Same goal should work
        sub2 = ctx.syllabus.create_subject(goal2.id, "Chemistry")
        topic = ctx.syllabus.create_topic(goal2.id, sub2.id, "Organic")
        assert topic.goal_id == goal2.id

    def test_tree_structure(self, paths):
        ctx = create_test_context(paths)
        goal = ctx.goals.create("Test")
        sub = ctx.syllabus.create_subject(goal.id, "Physics")
        t1 = ctx.syllabus.create_topic(goal.id, sub.id, "Mechanics")
        t2 = ctx.syllabus.create_topic(goal.id, sub.id, "Kinematics", parent_id=t1.id)
        t3 = ctx.syllabus.create_topic(goal.id, sub.id, "Dynamics", parent_id=t1.id)

        tree = ctx.syllabus.tree(goal.id)
        assert len(tree) == 1
        assert tree[0]["name"] == "Physics"
        assert len(tree[0]["topics"]) == 1  # Only top-level
        assert tree[0]["topics"][0]["name"] == "Mechanics"
        assert len(tree[0]["topics"][0]["children"]) == 2
        child_names = {c["name"] for c in tree[0]["topics"][0]["children"]}
        assert child_names == {"Kinematics", "Dynamics"}


class TestActivityService:
    def test_create_activity(self, paths):
        ctx = create_test_context(paths)
        goal = ctx.goals.create("Test")
        sub = ctx.syllabus.create_subject(goal.id, "Physics")
        topic = ctx.syllabus.create_topic(goal.id, sub.id, "Mechanics")
        
        act = ctx.activities.create(goal.id, "Read Chapter 1", topic_id=topic.id,
                                    category=Category.LEARNING.value, priority=Priority.HIGH.value,
                                    est_minutes=60)
        assert act.id is not None
        assert act.title == "Read Chapter 1"
        assert act.topic_id == topic.id
        assert act.category == "learning"
        assert act.priority == 1
        assert act.est_minutes == 60

    def test_activity_validation(self, paths):
        ctx = create_test_context(paths)
        goal = ctx.goals.create("Test")
        
        with pytest.raises(ActivityValidationError):
            ctx.activities.create(goal.id, "")  # empty title
        with pytest.raises(ActivityValidationError):
            ctx.activities.create(goal.id, "Test", category="invalid")
        with pytest.raises(ActivityValidationError):
            ctx.activities.create(goal.id, "Test", priority=5)
        with pytest.raises(ActivityValidationError):
            ctx.activities.create(goal.id, "Test", est_minutes=-1)

    def test_topic_goal_isolation(self, paths):
        ctx = create_test_context(paths)
        goal1 = ctx.goals.create("Goal 1")
        goal2 = ctx.goals.create("Goal 2")
        sub1 = ctx.syllabus.create_subject(goal1.id, "Physics")
        topic1 = ctx.syllabus.create_topic(goal1.id, sub1.id, "Mechanics")
        
        # Cannot create activity in goal2 with topic from goal1
        with pytest.raises(ActivityValidationError):
            ctx.activities.create(goal2.id, "Test", topic_id=topic1.id)

    def test_list_with_filters(self, paths):
        ctx = create_test_context(paths)
        goal = ctx.goals.create("Test")
        sub = ctx.syllabus.create_subject(goal.id, "Physics")
        topic = ctx.syllabus.create_topic(goal.id, sub.id, "Mechanics")
        
        ctx.activities.create(goal.id, "Learning task", topic_id=topic.id, category=Category.LEARNING.value, status=Status.NOT_STARTED.value)
        ctx.activities.create(goal.id, "Problem task", topic_id=topic.id, category=Category.PROBLEMS.value, status=Status.IN_PROGRESS.value)
        ctx.activities.create(goal.id, "Revision task", topic_id=topic.id, category=Category.REVISION.value, status=Status.COMPLETED.value)
        
        all_acts = ctx.activities.list(goal.id)
        assert len(all_acts) == 3
        
        learning = ctx.activities.list(goal.id, category=Category.LEARNING.value)
        assert len(learning) == 1
        assert learning[0].title == "Learning task"
        
        completed = ctx.activities.list(goal.id, status=Status.COMPLETED.value)
        assert len(completed) == 1
        assert completed[0].title == "Revision task"
        
        search = ctx.activities.list(goal.id, search="Problem")
        assert len(search) == 1

    def test_set_status_completes(self, paths):
        ctx = create_test_context(paths)
        goal = ctx.goals.create("Test")
        sub = ctx.syllabus.create_subject(goal.id, "Physics")
        topic = ctx.syllabus.create_topic(goal.id, sub.id, "Mechanics")
        
        act = ctx.activities.create(goal.id, "Test", topic_id=topic.id, status=Status.NOT_STARTED.value)
        updated = ctx.activities.set_status(act.id, Status.COMPLETED.value)
        assert updated.status == Status.COMPLETED.value
        assert updated.completed_at is not None

    def test_reschedule_increments_postponed(self, paths):
        ctx = create_test_context(paths)
        goal = ctx.goals.create("Test")
        sub = ctx.syllabus.create_subject(goal.id, "Physics")
        topic = ctx.syllabus.create_topic(goal.id, sub.id, "Mechanics")
        
        now = to_utc_naive(datetime.now())
        later = now + timedelta(hours=2)
        
        act = ctx.activities.create(goal.id, "Test", topic_id=topic.id, scheduled_start=now)
        assert act.postponed_count == 0
        
        # Reschedule to later
        updated = ctx.activities.reschedule(act.id, later)
        assert updated.postponed_count == 1
        assert updated.scheduled_start == later
        
        # Reschedule to earlier - should not increment
        earlier = now + timedelta(hours=1)
        updated = ctx.activities.reschedule(act.id, earlier)
        assert updated.postponed_count == 1

    def test_recurring_activity_creates_next_on_complete(self, paths):
        ctx = create_test_context(paths)
        goal = ctx.goals.create("Test")
        
        now = to_utc_naive(datetime.now())
        act = ctx.activities.create(goal.id, "Daily Task", scheduled_start=now, repeat=RecurrencePreset.DAILY)
        assert act.recurrence_id is not None
        
        # Complete it
        ctx.activities.set_status(act.id, Status.COMPLETED.value)
        
        # Should have created next occurrence
        acts = ctx.activities.list(goal.id)
        assert len(acts) == 2
        next_act = [a for a in acts if a.id != act.id][0]
        assert next_act.status == Status.NOT_STARTED.value
        assert next_act.origin == "recurring"
        # Next day at same time
        expected = from_utc_naive(act.scheduled_start) + timedelta(days=1)
        assert abs((next_act.scheduled_start - to_utc_naive(expected)).total_seconds()) < 60

    def test_no_duplicate_recurring_on_repeated_toggle(self, paths):
        ctx = create_test_context(paths)
        goal = ctx.goals.create("Test")
        
        now = to_utc_naive(datetime.now())
        act = ctx.activities.create(goal.id, "Daily Task", scheduled_start=now, repeat=RecurrencePreset.DAILY)
        
        # Complete
        ctx.activities.set_status(act.id, Status.COMPLETED.value)
        # Uncomplete
        ctx.activities.set_status(act.id, Status.NOT_STARTED.value)
        # Complete again
        ctx.activities.set_status(act.id, Status.COMPLETED.value)
        
        # Should still only have 2 total (original + 1 next)
        acts = ctx.activities.list(goal.id)
        assert len(acts) == 2

    def test_recurring_requires_date(self, paths):
        ctx = create_test_context(paths)
        goal = ctx.goals.create("Test")
        
        with pytest.raises(ActivityValidationError):
            ctx.activities.create(goal.id, "No date", repeat=RecurrencePreset.DAILY)

    def test_stop_recurrence(self, paths):
        ctx = create_test_context(paths)
        goal = ctx.goals.create("Test")
        
        now = to_utc_naive(datetime.now())
        act = ctx.activities.create(goal.id, "Daily Task", scheduled_start=now, repeat=RecurrencePreset.DAILY)
        assert act.recurrence_id is not None
        
        # Stop recurrence
        ctx.activities.update(act.id, repeat=RecurrencePreset.NONE)
        
        # Complete - should not create next
        ctx.activities.set_status(act.id, Status.COMPLETED.value)
        acts = ctx.activities.list(goal.id)
        assert len(acts) == 1


class TestProgressService:
    def test_subject_progress(self, paths):
        ctx = create_test_context(paths)
        goal = ctx.goals.create("Test")
        sub = ctx.syllabus.create_subject(goal.id, "Physics")
        
        t1 = ctx.syllabus.create_topic(goal.id, sub.id, "Mechanics")
        t2 = ctx.syllabus.create_topic(goal.id, sub.id, "Thermodynamics")
        
        # Mark one complete
        ctx.syllabus.update_topic(t1.id, status=Status.COMPLETED.value)
        
        prog = ctx.progress.subject_progress(goal.id)
        assert len(prog) == 1
        assert prog[0]["subject_name"] == "Physics"
        assert prog[0]["total_topics"] == 2
        assert prog[0]["completed_topics"] == 1
        assert prog[0]["progress_pct"] == 50.0

    def test_overall_goal_progress(self, paths):
        ctx = create_test_context(paths)
        goal = ctx.goals.create("Test")
        sub = ctx.syllabus.create_subject(goal.id, "Physics")
        
        t1 = ctx.syllabus.create_topic(goal.id, sub.id, "Mechanics")
        t2 = ctx.syllabus.create_topic(goal.id, sub.id, "Thermodynamics")
        t3 = ctx.syllabus.create_topic(goal.id, sub.id, "Optics")
        
        ctx.syllabus.update_topic(t1.id, status=Status.COMPLETED.value)
        ctx.syllabus.update_topic(t2.id, status=Status.COMPLETED.value)
        
        pct = ctx.progress.overall_goal_progress(goal.id)
        assert pct == 66.7  # 2/3 * 100

    def test_today_summary(self, paths):
        ctx = create_test_context(paths)
        goal = ctx.goals.create("Test")
        sub = ctx.syllabus.create_subject(goal.id, "Physics")
        topic = ctx.syllabus.create_topic(goal.id, sub.id, "Mechanics")
        
        now = to_utc_naive(datetime.now())
        ctx.activities.create(goal.id, "Task 1", topic_id=topic.id, scheduled_start=now, status=Status.COMPLETED.value, est_minutes=30)
        ctx.activities.create(goal.id, "Task 2", topic_id=topic.id, scheduled_start=now + timedelta(hours=2), status=Status.NOT_STARTED.value, est_minutes=45)
        
        summary = ctx.progress.today_summary(goal.id)
        assert summary["done_count"] == 1
        assert summary["pending_count"] == 1
        assert summary["done_minutes"] == 30
        assert summary["planned_minutes"] == 45

    def test_streak(self, paths):
        ctx = create_test_context(paths)
        goal = ctx.goals.create("Test")
        sub = ctx.syllabus.create_subject(goal.id, "Physics")
        topic = ctx.syllabus.create_topic(goal.id, sub.id, "Mechanics")
        
        today = datetime.now()
        # Today completed
        ctx.activities.create(goal.id, "Today", topic_id=topic.id, status=Status.COMPLETED.value,
                             completed_at=to_utc_naive(today))
        # Yesterday completed
        yesterday = today - timedelta(days=1)
        ctx.activities.create(goal.id, "Yesterday", topic_id=topic.id, status=Status.COMPLETED.value,
                             completed_at=to_utc_naive(yesterday))
        # Day before yesterday completed
        day_before = today - timedelta(days=2)
        ctx.activities.create(goal.id, "Day before", topic_id=topic.id, status=Status.COMPLETED.value,
                             completed_at=to_utc_naive(day_before))
        
        streak = ctx.progress.streak(goal.id)
        assert streak == 3

    def test_streak_ends_yesterday(self, paths):
        ctx = create_test_context(paths)
        goal = ctx.goals.create("Test")
        sub = ctx.syllabus.create_subject(goal.id, "Physics")
        topic = ctx.syllabus.create_topic(goal.id, sub.id, "Mechanics")
        
        today = datetime.now()
        # Today NOT completed
        # Yesterday completed
        yesterday = today - timedelta(days=1)
        ctx.activities.create(goal.id, "Yesterday", topic_id=topic.id, status=Status.COMPLETED.value,
                             completed_at=to_utc_naive(yesterday))
        
        streak = ctx.progress.streak(goal.id)
        assert streak == 1

    def test_upcoming(self, paths):
        ctx = create_test_context(paths)
        goal = ctx.goals.create("Test")
        sub = ctx.syllabus.create_subject(goal.id, "Physics")
        topic = ctx.syllabus.create_topic(goal.id, sub.id, "Mechanics")
        
        now = to_utc_naive(datetime.now())
        ctx.activities.create(goal.id, "Future 1", topic_id=topic.id, scheduled_start=now + timedelta(days=1), status=Status.NOT_STARTED.value)
        ctx.activities.create(goal.id, "Future 2", topic_id=topic.id, scheduled_start=now + timedelta(days=2), status=Status.NOT_STARTED.value)
        ctx.activities.create(goal.id, "Completed", topic_id=topic.id, scheduled_start=now - timedelta(days=1), status=Status.COMPLETED.value)
        
        upcoming = ctx.progress.upcoming(goal.id, limit=5)
        assert len(upcoming) == 2
        assert upcoming[0].title == "Future 1"
        assert upcoming[1].title == "Future 2"

    def test_days_to_deadline(self, paths):
        ctx = create_test_context(paths)
        today = date.today()
        future = today + timedelta(days=10)
        goal = ctx.goals.create("Test", deadline=future)
        
        days = ctx.progress.days_to_deadline(goal.id)
        assert days == 10

    def test_topic_progress_sync_on_activity_completion(self, paths):
        """Topic status follows progress-affecting activities."""
        ctx = create_test_context(paths)
        goal = ctx.goals.create("Test")
        sub = ctx.syllabus.create_subject(goal.id, "Physics")
        topic = ctx.syllabus.create_topic(goal.id, sub.id, "Mechanics")
        
        # Create learning activity (progress-affecting)
        act = ctx.activities.create(goal.id, "Learn Mechanics", topic_id=topic.id,
                                    category=Category.LEARNING.value, status=Status.NOT_STARTED.value)
        
        # Topic should be not_started
        assert ctx.syllabus.get_topic(topic.id).status == Status.NOT_STARTED.value
        
        # Start activity
        ctx.activities.set_status(act.id, Status.IN_PROGRESS.value)
        assert ctx.syllabus.get_topic(topic.id).status == Status.IN_PROGRESS.value
        
        # Complete activity
        ctx.activities.set_status(act.id, Status.COMPLETED.value)
        assert ctx.syllabus.get_topic(topic.id).status == Status.COMPLETED.value
        
        # Reopen activity
        ctx.activities.set_status(act.id, Status.NOT_STARTED.value)
        assert ctx.syllabus.get_topic(topic.id).status == Status.NOT_STARTED.value

    def test_topic_progress_ignores_revision_mock_interview_personal(self, paths):
        """Revision, mock-test, interview, personal don't reopen completed topic."""
        ctx = create_test_context(paths)
        goal = ctx.goals.create("Test")
        sub = ctx.syllabus.create_subject(goal.id, "Physics")
        topic = ctx.syllabus.create_topic(goal.id, sub.id, "Mechanics")
        
        # Complete topic via learning activity
        act1 = ctx.activities.create(goal.id, "Learn", topic_id=topic.id, category=Category.LEARNING.value)
        ctx.activities.set_status(act1.id, Status.COMPLETED.value)
        assert ctx.syllabus.get_topic(topic.id).status == Status.COMPLETED.value
        
        # Add revision activity, mark not_started
        act2 = ctx.activities.create(goal.id, "Revise", topic_id=topic.id, category=Category.REVISION.value, status=Status.NOT_STARTED.value)
        # Topic should remain completed
        assert ctx.syllabus.get_topic(topic.id).status == Status.COMPLETED.value
        
        # Same for mock_test, interview, personal
        for cat in [Category.MOCK_TEST.value, Category.INTERVIEW.value, Category.PERSONAL.value]:
            act = ctx.activities.create(goal.id, cat.title(), topic_id=topic.id, category=cat, status=Status.NOT_STARTED.value)
            assert ctx.syllabus.get_topic(topic.id).status == Status.COMPLETED.value

    def test_topic_progress_sync_on_delete(self, paths):
        ctx = create_test_context(paths)
        goal = ctx.goals.create("Test")
        sub = ctx.syllabus.create_subject(goal.id, "Physics")
        topic = ctx.syllabus.create_topic(goal.id, sub.id, "Mechanics")
        
        act = ctx.activities.create(goal.id, "Learn", topic_id=topic.id, category=Category.LEARNING.value)
        ctx.activities.set_status(act.id, Status.COMPLETED.value)
        assert ctx.syllabus.get_topic(topic.id).status == Status.COMPLETED.value
        
        ctx.activities.delete(act.id)
        assert ctx.syllabus.get_topic(topic.id).status == Status.NOT_STARTED.value