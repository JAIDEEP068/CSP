"""Syllabus service: subjects and nested topics CRUD, tree building, goal isolation."""
from __future__ import annotations

from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from studyplanner.db.models import Subject, Topic
from studyplanner.db.session import Database
from studyplanner.services.goal_service import GoalValidationError


class SyllabusValidationError(ValueError):
    """Raised when syllabus validation fails."""
    pass


class SyllabusService:
    def __init__(self, db: Database):
        self._db = db

    # Subjects
    def list_subjects(self, goal_id: int) -> list[Subject]:
        with self._db.session_scope() as s:
            stmt = select(Subject).where(Subject.goal_id == goal_id).order_by(Subject.order_index, Subject.name)
            return list(s.scalars(stmt).all())

    def get_subject(self, subject_id: int) -> Optional[Subject]:
        with self._db.session_scope() as s:
            return s.get(Subject, subject_id)

    def create_subject(self, goal_id: int, name: str, weight: float = 1.0, color: Optional[str] = None) -> Subject:
        if not name or not name.strip():
            raise SyllabusValidationError("Subject name is required")
        with self._db.session_scope() as s:
            # Verify goal exists
            from studyplanner.db.models import Goal
            goal = s.get(Goal, goal_id)
            if goal is None:
                raise SyllabusValidationError(f"Goal {goal_id} not found")
            # Get max order_index
            stmt = select(Subject.order_index).where(Subject.goal_id == goal_id).order_by(Subject.order_index.desc())
            max_order = s.scalar(stmt) or -1
            subject = Subject(
                goal_id=goal_id,
                name=name.strip(),
                weight=weight,
                color=color,
                order_index=max_order + 1,
            )
            s.add(subject)
            s.flush()
            return subject

    def update_subject(
        self,
        subject_id: int,
        *,
        name: Optional[str] = None,
        weight: Optional[float] = None,
        color: Optional[str] = None,
        order_index: Optional[int] = None,
    ) -> Subject:
        with self._db.session_scope() as s:
            subject = s.get(Subject, subject_id)
            if subject is None:
                raise SyllabusValidationError(f"Subject {subject_id} not found")
            if name is not None:
                subject.name = name.strip()
            if weight is not None:
                subject.weight = weight
            if color is not None:
                subject.color = color
            if order_index is not None:
                subject.order_index = order_index
            return subject

    def delete_subject(self, subject_id: int) -> None:
        with self._db.session_scope() as s:
            subject = s.get(Subject, subject_id)
            if subject is None:
                raise SyllabusValidationError(f"Subject {subject_id} not found")
            s.delete(subject)

    # Topics
    def list_topics(self, goal_id: int, subject_id: Optional[int] = None) -> list[Topic]:
        with self._db.session_scope() as s:
            stmt = select(Topic).where(Topic.goal_id == goal_id)
            if subject_id is not None:
                stmt = stmt.where(Topic.subject_id == subject_id)
            stmt = stmt.order_by(Topic.order_index, Topic.name)
            return list(s.scalars(stmt).all())

    def get_topic(self, topic_id: int) -> Optional[Topic]:
        with self._db.session_scope() as s:
            return s.get(Topic, topic_id)

    def create_topic(
        self,
        goal_id: int,
        subject_id: int,
        name: str,
        *,
        parent_id: Optional[int] = None,
        difficulty: int = 3,
        importance: int = 3,
        est_hours: float = 1.0,
        confidence: int = 0,
        status: str = "not_started",
        order_index: Optional[int] = None,
    ) -> Topic:
        self._validate_topic_fields(name, difficulty, importance, est_hours, confidence, status)
        with self._db.session_scope() as s:
            # Verify subject belongs to goal
            subject = s.get(Subject, subject_id)
            if subject is None or subject.goal_id != goal_id:
                raise SyllabusValidationError("Subject not found in this goal")
            # Verify parent belongs to same goal if provided
            if parent_id is not None:
                parent = s.get(Topic, parent_id)
                if parent is None or parent.goal_id != goal_id:
                    raise SyllabusValidationError("Parent topic not found in this goal")
            # Determine order_index
            if order_index is None:
                stmt = select(Topic.order_index).where(Topic.goal_id == goal_id, Topic.subject_id == subject_id)
                if parent_id is not None:
                    stmt = stmt.where(Topic.parent_id == parent_id)
                else:
                    stmt = stmt.where(Topic.parent_id.is_(None))
                stmt = stmt.order_by(Topic.order_index.desc())
                max_order = s.scalar(stmt) or -1
                order_index = max_order + 1
            topic = Topic(
                goal_id=goal_id,
                subject_id=subject_id,
                parent_id=parent_id,
                name=name.strip(),
                difficulty=difficulty,
                importance=importance,
                est_hours=est_hours,
                confidence=confidence,
                status=status,
                order_index=order_index,
            )
            s.add(topic)
            s.flush()
            return topic

    def update_topic(
        self,
        topic_id: int,
        *,
        name: Optional[str] = None,
        subject_id: Optional[int] = None,
        parent_id: Optional[int] = None,
        difficulty: Optional[int] = None,
        importance: Optional[int] = None,
        est_hours: Optional[float] = None,
        confidence: Optional[int] = None,
        status: Optional[str] = None,
        order_index: Optional[int] = None,
    ) -> Topic:
        with self._db.session_scope() as s:
            topic = s.get(Topic, topic_id)
            if topic is None:
                raise SyllabusValidationError(f"Topic {topic_id} not found")
            goal_id = topic.goal_id
            if name is not None:
                topic.name = name.strip()
            if subject_id is not None:
                subject = s.get(Subject, subject_id)
                if subject is None or subject.goal_id != goal_id:
                    raise SyllabusValidationError("Subject not found in this goal")
                topic.subject_id = subject_id
            if parent_id is not None:
                parent = s.get(Topic, parent_id)
                if parent is None or parent.goal_id != goal_id:
                    raise SyllabusValidationError("Parent topic not found in this goal")
                if parent_id == topic_id:
                    raise SyllabusValidationError("Topic cannot be its own parent")
                topic.parent_id = parent_id
            if difficulty is not None:
                if not 1 <= difficulty <= 5:
                    raise SyllabusValidationError("Difficulty must be 1-5")
                topic.difficulty = difficulty
            if importance is not None:
                if not 1 <= importance <= 5:
                    raise SyllabusValidationError("Importance must be 1-5")
                topic.importance = importance
            if est_hours is not None:
                if est_hours < 0:
                    raise SyllabusValidationError("Estimated hours cannot be negative")
                topic.est_hours = est_hours
            if confidence is not None:
                if not 0 <= confidence <= 100:
                    raise SyllabusValidationError("Confidence must be 0-100")
                topic.confidence = confidence
            if status is not None:
                from studyplanner.domain.enums import Status
                if status not in Status.all():
                    raise SyllabusValidationError(f"Invalid status: {status}")
                topic.status = status
            if order_index is not None:
                topic.order_index = order_index
            return topic

    def delete_topic(self, topic_id: int) -> None:
        with self._db.session_scope() as s:
            topic = s.get(Topic, topic_id)
            if topic is None:
                raise SyllabusValidationError(f"Topic {topic_id} not found")
            s.delete(topic)

    # Tree
    def tree(self, goal_id: int) -> list[dict]:
        """Return nested tree: subjects with their topics (including subtopics)."""
        with self._db.session_scope() as s:
            subjects = s.scalars(
                select(Subject).where(Subject.goal_id == goal_id).order_by(Subject.order_index, Subject.name)
            ).all()
            topics = s.scalars(
                select(Topic).where(Topic.goal_id == goal_id).order_by(Topic.order_index, Topic.name)
            ).all()

        # Build topic lookup
        topic_map: dict[int, dict] = {}
        for t in topics:
            topic_map[t.id] = {
                "id": t.id,
                "subject_id": t.subject_id,
                "parent_id": t.parent_id,
                "name": t.name,
                "difficulty": t.difficulty,
                "importance": t.importance,
                "est_hours": t.est_hours,
                "confidence": t.confidence,
                "status": t.status,
                "order_index": t.order_index,
                "completed_at": t.completed_at,
                "children": [],
            }

        # Build tree
        roots: list[dict] = []
        for t in topics:
            node = topic_map[t.id]
            if t.parent_id is None:
                roots.append(node)
            else:
                parent = topic_map.get(t.parent_id)
                if parent:
                    parent["children"].append(node)

        # Sort children by order_index
        def sort_children(nodes: list[dict]) -> None:
            nodes.sort(key=lambda x: (x["order_index"], x["name"]))
            for n in nodes:
                sort_children(n["children"])

        sort_children(roots)

        # Attach to subjects
        result = []
        for sub in subjects:
            sub_topics = [t for t in roots if t["subject_id"] == sub.id]
            result.append({
                "id": sub.id,
                "name": sub.name,
                "weight": sub.weight,
                "color": sub.color,
                "order_index": sub.order_index,
                "topics": sub_topics,
            })
        return result

    def _validate_topic_fields(
        self,
        name: str,
        difficulty: int,
        importance: int,
        est_hours: float,
        confidence: int,
        status: str,
    ) -> None:
        if not name or not name.strip():
            raise SyllabusValidationError("Topic name is required")
        if not 1 <= difficulty <= 5:
            raise SyllabusValidationError("Difficulty must be 1-5")
        if not 1 <= importance <= 5:
            raise SyllabusValidationError("Importance must be 1-5")
        if est_hours < 0:
            raise SyllabusValidationError("Estimated hours cannot be negative")
        if not 0 <= confidence <= 100:
            raise SyllabusValidationError("Confidence must be 0-100")
        from studyplanner.domain.enums import Status
        if status not in Status.all():
            raise SyllabusValidationError(f"Invalid status: {status}")