"""Full application schema. Every goal-owned row cascades from `goals` so
workspaces never mix and deleting a goal removes only its own data."""
from __future__ import annotations

from datetime import date, datetime
from typing import Optional

from sqlalchemy import JSON, Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, utcnow

CASCADE = "CASCADE"
SET_NULL = "SET NULL"


class Goal(Base):
    __tablename__ = "goals"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    type: Mapped[str] = mapped_column(String(30), default="custom")  # exam|career|internship|placement|custom
    description: Mapped[str] = mapped_column(Text, default="")
    syllabus_text: Mapped[str] = mapped_column(Text, default="")
    deadline: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    daily_hours: Mapped[float] = mapped_column(Float, default=2.0)
    status: Mapped[str] = mapped_column(String(20), default="active")  # active|archived|completed
    color: Mapped[str] = mapped_column(String(9), default="#7c83ff")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)

    subjects: Mapped[list["Subject"]] = relationship(cascade="all, delete-orphan", passive_deletes=True)


class Subject(Base):
    __tablename__ = "subjects"
    id: Mapped[int] = mapped_column(primary_key=True)
    goal_id: Mapped[int] = mapped_column(ForeignKey("goals.id", ondelete=CASCADE), index=True)
    name: Mapped[str] = mapped_column(String(200))
    weight: Mapped[float] = mapped_column(Float, default=1.0)
    color: Mapped[Optional[str]] = mapped_column(String(9), nullable=True)
    order_index: Mapped[int] = mapped_column(Integer, default=0)


class Topic(Base):
    __tablename__ = "topics"
    id: Mapped[int] = mapped_column(primary_key=True)
    goal_id: Mapped[int] = mapped_column(ForeignKey("goals.id", ondelete=CASCADE), index=True)
    subject_id: Mapped[int] = mapped_column(ForeignKey("subjects.id", ondelete=CASCADE), index=True)
    parent_id: Mapped[Optional[int]] = mapped_column(ForeignKey("topics.id", ondelete=CASCADE), nullable=True)
    name: Mapped[str] = mapped_column(String(300))
    difficulty: Mapped[int] = mapped_column(Integer, default=3)  # 1-5
    importance: Mapped[int] = mapped_column(Integer, default=3)  # 1-5
    est_hours: Mapped[float] = mapped_column(Float, default=1.0)
    confidence: Mapped[int] = mapped_column(Integer, default=0)  # 0-100 self-rated
    status: Mapped[str] = mapped_column(String(20), default="not_started")
    order_index: Mapped[int] = mapped_column(Integer, default=0)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


class RecurrenceRule(Base):
    __tablename__ = "recurrence_rules"
    id: Mapped[int] = mapped_column(primary_key=True)
    rrule: Mapped[str] = mapped_column(String(500))
    starts_on: Mapped[date] = mapped_column(Date)
    until: Mapped[Optional[date]] = mapped_column(Date, nullable=True)


class Plan(Base):
    __tablename__ = "plans"
    id: Mapped[int] = mapped_column(primary_key=True)
    goal_id: Mapped[int] = mapped_column(ForeignKey("goals.id", ondelete=CASCADE), index=True)
    name: Mapped[str] = mapped_column(String(200))
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(20), default="active")  # active|superseded
    params: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class PlanRevision(Base):
    """A proposed replan. Nothing is applied until status becomes 'applied'."""
    __tablename__ = "plan_revisions"
    id: Mapped[int] = mapped_column(primary_key=True)
    plan_id: Mapped[int] = mapped_column(ForeignKey("plans.id", ondelete=CASCADE), index=True)
    status: Mapped[str] = mapped_column(String(20), default="proposed")  # proposed|applied|rejected
    reason: Mapped[str] = mapped_column(Text, default="")
    diff: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


class Activity(Base):
    __tablename__ = "activities"
    id: Mapped[int] = mapped_column(primary_key=True)
    goal_id: Mapped[int] = mapped_column(ForeignKey("goals.id", ondelete=CASCADE), index=True)
    topic_id: Mapped[Optional[int]] = mapped_column(ForeignKey("topics.id", ondelete=SET_NULL), nullable=True)
    recurrence_id: Mapped[Optional[int]] = mapped_column(ForeignKey("recurrence_rules.id", ondelete=SET_NULL), nullable=True)
    plan_id: Mapped[Optional[int]] = mapped_column(ForeignKey("plans.id", ondelete=SET_NULL), nullable=True)
    title: Mapped[str] = mapped_column(String(300))
    description: Mapped[str] = mapped_column(Text, default="")
    category: Mapped[str] = mapped_column(String(30), default="learning")
    priority: Mapped[int] = mapped_column(Integer, default=2)  # 1 high .. 3 low
    status: Mapped[str] = mapped_column(String(20), default="not_started")
    due_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    scheduled_start: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    est_minutes: Mapped[int] = mapped_column(Integer, default=30)
    actual_minutes: Mapped[int] = mapped_column(Integer, default=0)
    postponed_count: Mapped[int] = mapped_column(Integer, default=0)
    origin: Mapped[str] = mapped_column(String(10), default="manual")  # manual|ai
    notes: Mapped[str] = mapped_column(Text, default="")
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)

    topic: Mapped[Optional["Topic"]] = relationship()


class Event(Base):
    __tablename__ = "events"
    id: Mapped[int] = mapped_column(primary_key=True)
    goal_id: Mapped[Optional[int]] = mapped_column(ForeignKey("goals.id", ondelete=CASCADE), nullable=True, index=True)
    activity_id: Mapped[Optional[int]] = mapped_column(ForeignKey("activities.id", ondelete=SET_NULL), nullable=True)
    recurrence_id: Mapped[Optional[int]] = mapped_column(ForeignKey("recurrence_rules.id", ondelete=SET_NULL), nullable=True)
    title: Mapped[str] = mapped_column(String(300))
    description: Mapped[str] = mapped_column(Text, default="")
    location: Mapped[str] = mapped_column(String(300), default="")
    category: Mapped[str] = mapped_column(String(30), default="study")
    start_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    end_at: Mapped[datetime] = mapped_column(DateTime)
    all_day: Mapped[bool] = mapped_column(Boolean, default=False)
    reminder_minutes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    google_event_id: Mapped[Optional[str]] = mapped_column(String(200), nullable=True, unique=True)
    google_etag: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)  # soft delete for sync


class FocusSession(Base):
    __tablename__ = "focus_sessions"
    id: Mapped[int] = mapped_column(primary_key=True)
    goal_id: Mapped[Optional[int]] = mapped_column(ForeignKey("goals.id", ondelete=CASCADE), nullable=True, index=True)
    activity_id: Mapped[Optional[int]] = mapped_column(ForeignKey("activities.id", ondelete=SET_NULL), nullable=True)
    topic_id: Mapped[Optional[int]] = mapped_column(ForeignKey("topics.id", ondelete=SET_NULL), nullable=True)
    mode: Mapped[str] = mapped_column(String(20), default="pomodoro")  # pomodoro|custom|stopwatch
    planned_seconds: Mapped[int] = mapped_column(Integer, default=0)
    actual_seconds: Mapped[int] = mapped_column(Integer, default=0)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    ended_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    completed: Mapped[bool] = mapped_column(Boolean, default=False)
    activity_completed: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)


class MockTest(Base):
    __tablename__ = "mock_tests"
    id: Mapped[int] = mapped_column(primary_key=True)
    goal_id: Mapped[int] = mapped_column(ForeignKey("goals.id", ondelete=CASCADE), index=True)
    name: Mapped[str] = mapped_column(String(200))
    taken_at: Mapped[datetime] = mapped_column(DateTime)
    score: Mapped[float] = mapped_column(Float, default=0.0)
    max_score: Mapped[float] = mapped_column(Float, default=100.0)
    accuracy: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    duration_min: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    subject_breakdown: Mapped[dict] = mapped_column(JSON, default=dict)
    notes: Mapped[str] = mapped_column(Text, default="")


class Note(Base):
    __tablename__ = "notes"
    id: Mapped[int] = mapped_column(primary_key=True)
    goal_id: Mapped[int] = mapped_column(ForeignKey("goals.id", ondelete=CASCADE), index=True)
    topic_id: Mapped[Optional[int]] = mapped_column(ForeignKey("topics.id", ondelete=SET_NULL), nullable=True)
    activity_id: Mapped[Optional[int]] = mapped_column(ForeignKey("activities.id", ondelete=SET_NULL), nullable=True)
    title: Mapped[str] = mapped_column(String(300), default="")
    body: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)


class NotificationLog(Base):
    __tablename__ = "notification_log"
    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(30))
    dedupe_key: Mapped[str] = mapped_column(String(200), unique=True)  # prevents repeat toasts
    fired_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Setting(Base):
    """Non-secret settings only. API keys and OAuth tokens live in Windows Credential Manager."""
    __tablename__ = "settings"
    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value: Mapped[str] = mapped_column(Text, default="")


class AiRun(Base):
    __tablename__ = "ai_runs"
    id: Mapped[int] = mapped_column(primary_key=True)
    purpose: Mapped[str] = mapped_column(String(50))
    provider: Mapped[str] = mapped_column(String(50), default="omniroute")
    model: Mapped[str] = mapped_column(String(200), default="")
    status: Mapped[str] = mapped_column(String(20), default="ok")
    latency_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    prompt_tokens: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    completion_tokens: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    error: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class GoogleSyncState(Base):
    __tablename__ = "google_sync_state"
    id: Mapped[int] = mapped_column(primary_key=True)
    account_email: Mapped[str] = mapped_column(String(200), default="")
    calendar_id: Mapped[str] = mapped_column(String(200), default="primary")
    sync_token: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    last_synced_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
