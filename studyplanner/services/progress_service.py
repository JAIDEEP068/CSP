"""Progress service: per-subject completion, overall goal %, today's summary, streak, upcoming."""
from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta
from typing import Optional

from sqlalchemy import select, func, or_
from sqlalchemy.orm import Session, joinedload

from studyplanner.db.models import Goal, Subject, Topic, Activity
from studyplanner.db.session import Database
from studyplanner.domain.enums import Status, Category
from studyplanner.domain.timeutil import from_utc_naive, now_utc_naive, date_to_utc_range


class ProgressService:
    def __init__(self, db: Database):
        self._db = db

    def subject_progress(self, goal_id: int) -> list[dict]:
        """Per-subject completion: completed topics / total topics."""
        with self._db.session_scope() as s:
            subjects = s.scalars(
                select(Subject).where(Subject.goal_id == goal_id).order_by(Subject.order_index, Subject.name)
            ).all()

            # Get topic counts per subject
            topic_counts = s.execute(
                select(Topic.subject_id, func.count(Topic.id))
                .where(Topic.goal_id == goal_id)
                .group_by(Topic.subject_id)
            ).all()
            total_by_subject = {sid: cnt for sid, cnt in topic_counts}

            completed_counts = s.execute(
                select(Topic.subject_id, func.count(Topic.id))
                .where(Topic.goal_id == goal_id, Topic.status == Status.COMPLETED.value)
                .group_by(Topic.subject_id)
            ).all()
            completed_by_subject = {sid: cnt for sid, cnt in completed_counts}

            result = []
            for sub in subjects:
                total = total_by_subject.get(sub.id, 0)
                completed = completed_by_subject.get(sub.id, 0)
                pct = (completed / total * 100) if total > 0 else 0
                result.append({
                    "subject_id": sub.id,
                    "subject_name": sub.name,
                    "color": sub.color,
                    "total_topics": total,
                    "completed_topics": completed,
                    "progress_pct": round(pct, 1),
                })
            return result

    def overall_goal_progress(self, goal_id: int) -> float:
        """Overall goal completion percentage."""
        with self._db.session_scope() as s:
            total = s.scalar(
                select(func.count(Topic.id)).where(Topic.goal_id == goal_id)
            ) or 0
            if total == 0:
                return 0.0
            completed = s.scalar(
                select(func.count(Topic.id)).where(Topic.goal_id == goal_id, Topic.status == Status.COMPLETED.value)
            ) or 0
            return round(completed / total * 100, 1)

    def today_summary(self, goal_id: int) -> dict:
        """Today's summary: done, pending, planned minutes."""
        today_local = datetime.now().date()
        start_utc, end_utc = date_to_utc_range(today_local)

        with self._db.session_scope() as s:
            # Activities with scheduled_start or due_at today
            stmt = select(Activity).where(
                Activity.goal_id == goal_id,
                or_(
                    Activity.scheduled_start >= start_utc,
                    Activity.scheduled_start < end_utc,
                    Activity.due_at >= start_utc,
                    Activity.due_at < end_utc,
                )
            )
            activities = list(s.scalars(stmt).all())

        done = [a for a in activities if a.status == Status.COMPLETED.value]
        pending = [a for a in activities if a.status != Status.COMPLETED.value]

        planned_minutes = sum(a.est_minutes for a in pending)
        done_minutes = sum(a.est_minutes for a in done)  # estimated, not actual

        return {
            "date": today_local,
            "done_count": len(done),
            "pending_count": len(pending),
            "planned_minutes": planned_minutes,
            "done_minutes": done_minutes,
            "activities_done": done,
            "activities_pending": pending,
        }

    def activity_counts(self, goal_id: int) -> dict:
        """Count activities by status for the goal."""
        with self._db.session_scope() as s:
            counts = s.execute(
                select(Activity.status, func.count(Activity.id))
                .where(Activity.goal_id == goal_id)
                .group_by(Activity.status)
            ).all()
            return {status: count for status, count in counts}

    def streak(self, goal_id: int) -> int:
        """Consecutive local days with a completed activity, ending today or yesterday."""
        with self._db.session_scope() as s:
            # Get all distinct local dates with completed activities
            completed = s.scalars(
                select(Activity)
                .where(Activity.goal_id == goal_id, Activity.status == Status.COMPLETED.value)
                .options(joinedload(Activity.topic))
            ).all()

        if not completed:
            return 0

        # Convert completed_at to local dates
        completed_dates = set()
        for a in completed:
            if a.completed_at:
                local_dt = from_utc_naive(a.completed_at)
                completed_dates.add(local_dt.date())

        # Check streak ending today or yesterday
        today = datetime.now().date()
        streak = 0
        check_date = today

        # If no activity completed today, check if yesterday had one (streak can end yesterday)
        if today not in completed_dates:
            check_date = today - timedelta(days=1)
            if check_date not in completed_dates:
                return 0

        while check_date in completed_dates:
            streak += 1
            check_date -= timedelta(days=1)

        return streak

    def upcoming(self, goal_id: int, limit: int = 10) -> list[Activity]:
        """Next pending activities by due date (scheduled_start preferred, then due_at)."""
        now_utc = now_utc_naive()
        with self._db.session_scope() as s:
            # First try scheduled_start
            stmt = select(Activity).where(
                Activity.goal_id == goal_id,
                Activity.status != Status.COMPLETED.value,
                Activity.status != Status.SKIPPED.value,
                Activity.scheduled_start >= now_utc,
            ).order_by(Activity.scheduled_start).limit(limit)
            result = list(s.scalars(stmt).all())

            if len(result) < limit:
                # Fill with due_at
                remaining = limit - len(result)
                stmt2 = select(Activity).where(
                    Activity.goal_id == goal_id,
                    Activity.status != Status.COMPLETED.value,
                    Activity.status != Status.SKIPPED.value,
                    Activity.scheduled_start.is_(None),
                    Activity.due_at >= now_utc,
                ).order_by(Activity.due_at).limit(remaining)
                result.extend(s.scalars(stmt2).all())

            return result[:limit]

    def days_to_deadline(self, goal_id: int) -> Optional[int]:
        """Days from today to goal deadline (local)."""
        with self._db.session_scope() as s:
            goal = s.get(Goal, goal_id)
            if goal and goal.deadline:
                today = datetime.now().date()
                delta = goal.deadline - today
                return delta.days
        return None