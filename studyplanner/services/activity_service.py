"""Activity service: CRUD, filters, status transitions, reschedule, recurrence, topic progress sync."""
from __future__ import annotations

from datetime import datetime, date
from typing import Optional

from sqlalchemy import select, func, or_
from sqlalchemy.orm import Session, joinedload

from studyplanner.db.models import Activity, Topic, RecurrenceRule, Subject, Goal
from studyplanner.db.session import Database
from studyplanner.domain.enums import Category, Status, Priority
from studyplanner.domain.recurrence import next_occurrence, create_recurrence_rrule, RECURRENCE_PRESETS, RecurrencePreset
from studyplanner.domain.timeutil import to_utc_naive, from_utc_naive, now_utc_naive


class ActivityValidationError(ValueError):
    """Raised when activity validation fails."""
    pass


class ActivityService:
    def __init__(self, db: Database, syllabus_service: "SyllabusService"):
        self._db = db
        self._syllabus = syllabus_service

    def list(
        self,
        goal_id: int,
        *,
        status: Optional[str] = None,
        category: Optional[str] = None,
        subject_id: Optional[int] = None,
        search: Optional[str] = None,
        include_completed: bool = True,
    ) -> list[Activity]:
        with self._db.session_scope() as s:
            stmt = select(Activity).where(Activity.goal_id == goal_id).options(joinedload(Activity.topic))
            if status:
                stmt = stmt.where(Activity.status == status)
            if category:
                stmt = stmt.where(Activity.category == category)
            if subject_id is not None:
                stmt = stmt.where(Activity.topic.has(Topic.subject_id == subject_id))
            if search:
                stmt = stmt.where(Activity.title.ilike(f"%{search}%"))
            if not include_completed:
                stmt = stmt.where(Activity.status != Status.COMPLETED.value)
            stmt = stmt.order_by(Activity.scheduled_start.nulls_last(), Activity.due_at.nulls_last(), Activity.created_at.desc())
            return list(s.scalars(stmt).unique().all())

    def get(self, activity_id: int) -> Optional[Activity]:
        with self._db.session_scope() as s:
            return s.get(Activity, activity_id)

    def create(
        self,
        goal_id: int,
        title: str,
        *,
        topic_id: Optional[int] = None,
        category: str = Category.LEARNING.value,
        priority: int = Priority.MEDIUM.value,
        status: str = Status.NOT_STARTED.value,
        due_at: Optional[datetime] = None,
        scheduled_start: Optional[datetime] = None,
        est_minutes: int = 30,
        repeat: str = RecurrencePreset.NONE,
        notes: str = "",
        origin: str = "manual",
        completed_at: Optional[datetime] = None,
    ) -> Activity:
        self._validate_fields(goal_id, title, topic_id, category, priority, status, est_minutes, repeat, due_at, scheduled_start)
        with self._db.session_scope() as s:
            recurrence_id = None
            if repeat != RecurrencePreset.NONE:
                # Need a start date for recurrence
                start_dt = scheduled_start or due_at
                if start_dt is None:
                    raise ActivityValidationError("Recurring activities require a due date or scheduled start")
                rule = RecurrenceRule(
                    rrule=create_recurrence_rrule(repeat, from_utc_naive(start_dt).date()),
                    starts_on=from_utc_naive(start_dt).date(),
                )
                s.add(rule)
                s.flush()
                recurrence_id = rule.id

            activity = Activity(
                goal_id=goal_id,
                topic_id=topic_id,
                recurrence_id=recurrence_id,
                title=title.strip(),
                category=category,
                priority=priority,
                status=status,
                due_at=due_at,
                scheduled_start=scheduled_start,
                est_minutes=est_minutes,
                origin=origin,
                notes=notes.strip(),
                completed_at=completed_at,
            )
            s.add(activity)
            s.flush()
            self._sync_topic_progress_on_change(s, activity)
            return activity

    def update(
        self,
        activity_id: int,
        *,
        title: Optional[str] = None,
        topic_id: Optional[int] = None,
        category: Optional[str] = None,
        priority: Optional[int] = None,
        status: Optional[str] = None,
        due_at: Optional[datetime] = None,
        scheduled_start: Optional[datetime] = None,
        est_minutes: Optional[int] = None,
        repeat: Optional[str] = None,
        notes: Optional[str] = None,
    ) -> Activity:
        with self._db.session_scope() as s:
            activity = s.get(Activity, activity_id)
            if activity is None:
                raise ActivityValidationError(f"Activity {activity_id} not found")
            goal_id = activity.goal_id

            old_topic_id = activity.topic_id
            old_status = activity.status
            old_repeat = activity.recurrence_id is not None

            if title is not None:
                activity.title = title.strip()
            if topic_id is not None:
                if topic_id != 0:
                    # Verify topic belongs to same goal
                    topic = s.get(Topic, topic_id)
                    if topic is None or topic.goal_id != goal_id:
                        raise ActivityValidationError("Topic not found in this goal")
                    activity.topic_id = topic_id
                else:
                    activity.topic_id = None
            if category is not None:
                if category not in Category.all():
                    raise ActivityValidationError(f"Invalid category: {category}")
                activity.category = category
            if priority is not None:
                if priority not in Priority.all():
                    raise ActivityValidationError(f"Invalid priority: {priority}")
                activity.priority = priority
            if status is not None:
                if status not in Status.all():
                    raise ActivityValidationError(f"Invalid status: {status}")
                activity.status = status
            if due_at is not None:
                activity.due_at = due_at
            if scheduled_start is not None:
                activity.scheduled_start = scheduled_start
            if est_minutes is not None:
                if est_minutes < 0:
                    raise ActivityValidationError("Estimated minutes cannot be negative")
                activity.est_minutes = est_minutes
            if notes is not None:
                activity.notes = notes.strip()

            # Handle repeat changes
            if repeat is not None:
                if repeat == RecurrencePreset.NONE:
                    # Stop the series
                    if activity.recurrence_id:
                        s.delete(s.get(RecurrenceRule, activity.recurrence_id))
                        activity.recurrence_id = None
                else:
                    # Start or change recurrence
                    if repeat not in RECURRENCE_PRESETS:
                        raise ActivityValidationError(f"Invalid repeat preset: {repeat}")
                    start_dt = scheduled_start or due_at or activity.scheduled_start or activity.due_at
                    if start_dt is None:
                        raise ActivityValidationError("Recurring activities require a due date or scheduled start")
                    if activity.recurrence_id:
                        rule = s.get(RecurrenceRule, activity.recurrence_id)
                        if rule:
                            rule.rrule = create_recurrence_rrule(repeat, from_utc_naive(start_dt).date())
                            rule.starts_on = from_utc_naive(start_dt).date()
                    else:
                        rule = RecurrenceRule(
                            rrule=create_recurrence_rrule(repeat, from_utc_naive(start_dt).date()),
                            starts_on=from_utc_naive(start_dt).date(),
                        )
                        s.add(rule)
                        s.flush()
                        activity.recurrence_id = rule.id

            # Handle status transitions (completion, skipping)
            new_status = activity.status
            if new_status != old_status:
                if new_status == Status.COMPLETED.value:
                    activity.completed_at = now_utc_naive()
                elif old_status == Status.COMPLETED.value:
                    activity.completed_at = None

                # Handle recurrence: create next occurrence when completing or skipping
                if (new_status in (Status.COMPLETED.value, Status.SKIPPED.value) and
                    activity.recurrence_id and
                    (activity.due_at or activity.scheduled_start)):
                    self._create_next_occurrence(s, activity)

            # Sync topic progress if relevant fields changed
            topic_changed = (topic_id is not None and topic_id != old_topic_id)
            status_changed = (status is not None and status != old_status)
            if topic_changed or status_changed or category is not None:
                self._sync_topic_progress_on_change(s, activity, old_topic_id=old_topic_id)

            return activity

    def delete(self, activity_id: int) -> None:
        with self._db.session_scope() as s:
            activity = s.get(Activity, activity_id)
            if activity is None:
                raise ActivityValidationError(f"Activity {activity_id} not found")
            old_topic_id = activity.topic_id
            s.delete(activity)
            # Sync topic progress after deletion
            self._sync_topic_progress_on_change(s, None, old_topic_id=old_topic_id)

    def set_status(self, activity_id: int, status: str) -> Activity:
        return self.update(activity_id, status=status)

    def reschedule(self, activity_id: int, new_start: datetime) -> Activity:
        """Reschedule an activity. Increments postponed_count only when moved later."""
        with self._db.session_scope() as s:
            activity = s.get(Activity, activity_id)
            if activity is None:
                raise ActivityValidationError(f"Activity {activity_id} not found")
            if activity.scheduled_start is not None and new_start > activity.scheduled_start:
                activity.postponed_count += 1
            activity.scheduled_start = new_start
            # If status was completed and we're rescheduling, reopen it
            if activity.status == Status.COMPLETED.value:
                activity.status = Status.NOT_STARTED.value
                activity.completed_at = None
            self._sync_topic_progress_on_change(s, activity)
            return activity

    def _validate_fields(
        self,
        goal_id: int,
        title: str,
        topic_id: Optional[int],
        category: str,
        priority: int,
        status: str,
        est_minutes: int,
        repeat: str,
        due_at: Optional[datetime],
        scheduled_start: Optional[datetime],
    ) -> None:
        if not title or not title.strip():
            raise ActivityValidationError("Title is required")
        if category not in Category.all():
            raise ActivityValidationError(f"Invalid category: {category}")
        if priority not in Priority.all():
            raise ActivityValidationError(f"Invalid priority: {priority}")
        if status not in Status.all():
            raise ActivityValidationError(f"Invalid status: {status}")
        if est_minutes < 0:
            raise ActivityValidationError("Estimated minutes cannot be negative")
        if repeat not in RECURRENCE_PRESETS:
            raise ActivityValidationError(f"Invalid repeat preset: {repeat}")
        if repeat != RecurrencePreset.NONE and due_at is None and scheduled_start is None:
            raise ActivityValidationError("Recurring activities require a due date or scheduled start")
        if topic_id is not None:
            topic = self._syllabus.get_topic(topic_id)
            if topic is None or topic.goal_id != goal_id:
                raise ActivityValidationError("Topic not found in this goal")

    def _create_next_occurrence(self, session: Session, activity: Activity) -> None:
        """Create the next occurrence of a recurring activity."""
        rule = session.get(RecurrenceRule, activity.recurrence_id)
        if not rule:
            return

        # Determine the base datetime for next occurrence
        base_dt = activity.scheduled_start or activity.due_at
        if base_dt is None:
            return

        # Convert to aware local time for next_occurrence
        base_aware = from_utc_naive(base_dt)
        next_aware = next_occurrence(base_aware, rule.rrule.split(";")[0].replace("FREQ=", "").lower(), until=rule.until)
        if next_aware is None:
            return

        next_utc = to_utc_naive(next_aware)

        # Check for duplicate (same recurrence_id, same scheduled_start)
        existing = session.scalars(
            select(Activity).where(
                Activity.recurrence_id == activity.recurrence_id,
                Activity.scheduled_start == next_utc,
            )
        ).first()
        if existing:
            return

        # Create new occurrence
        new_activity = Activity(
            goal_id=activity.goal_id,
            topic_id=activity.topic_id,
            recurrence_id=activity.recurrence_id,
            title=activity.title,
            description=activity.description,
            category=activity.category,
            priority=activity.priority,
            status=Status.NOT_STARTED.value,
            due_at=next_utc if activity.due_at else None,
            scheduled_start=next_utc if activity.scheduled_start else None,
            est_minutes=activity.est_minutes,
            origin="recurring",
            notes=activity.notes,
        )
        session.add(new_activity)
        self._sync_topic_progress_on_change(session, new_activity)

    def _sync_topic_progress_on_change(
        self,
        session: Session,
        activity: Optional[Activity],
        *,
        old_topic_id: Optional[int] = None,
    ) -> None:
        """Sync topic status based on linked progress-affecting activities."""
        from studyplanner.domain.enums import PROGRESS_CATEGORIES

        topic_ids = set()
        if activity and activity.topic_id:
            topic_ids.add(activity.topic_id)
        if old_topic_id:
            topic_ids.add(old_topic_id)

        for topic_id in topic_ids:
            topic = session.get(Topic, topic_id)
            if not topic:
                continue

            # Get all progress-affecting activities for this topic
            activities = session.scalars(
                select(Activity).where(
                    Activity.topic_id == topic_id,
                    Activity.category.in_(PROGRESS_CATEGORIES),
                )
            ).all()

            if not activities:
                # No activities -> not_started
                if topic.status != Status.NOT_STARTED.value:
                    topic.status = Status.NOT_STARTED.value
                    topic.completed_at = None
                continue

            completed = [a for a in activities if a.status == Status.COMPLETED.value]
            in_progress = [a for a in activities if a.status == Status.IN_PROGRESS.value]

            if len(completed) == len(activities):
                # All completed
                if topic.status != Status.COMPLETED.value:
                    topic.status = Status.COMPLETED.value
                    topic.completed_at = now_utc_naive()
            elif completed or in_progress:
                # Some started
                if topic.status == Status.NOT_STARTED.value:
                    topic.status = Status.IN_PROGRESS.value
                    topic.completed_at = None
            else:
                # None started
                if topic.status != Status.NOT_STARTED.value:
                    topic.status = Status.NOT_STARTED.value
                    topic.completed_at = None