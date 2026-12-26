from datetime import datetime

from sqlalchemy import (
    String,
    Text,
    Integer,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    JSON,
    UniqueConstraint,
)

from sqlalchemy.orm import Mapped, mapped_column, relationship

from database import Base


class Student(Base):

    __tablename__ = "students"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True
    )

    # Legacy database column; new signups receive an opaque value not exposed to participants.
    participant_id: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        index=True
    )

    name: Mapped[str] = mapped_column(
        String(150)
    )

    email: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        index=True
    )

    # Retained for compatibility with existing databases. Participant sign-in
    # no longer uses a password; this holds an unshared random value on signup.
    password_hash: Mapped[str] = mapped_column(String(500))

    consent_accepted_at: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True
    )

    consent_signature_encrypted: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )

    pretest_completed: Mapped[bool] = mapped_column(
        Boolean,
        default=False
    )

    pretest_verified_at: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True
    )

    pretest_score: Mapped[float | None] = mapped_column(Float, nullable=True)

    pretest_completed_at: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True
    )

    intervention_completed: Mapped[bool] = mapped_column(
        Boolean,
        default=False
    )

    intervention_completed_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True
    )

    posttest_completed: Mapped[bool] = mapped_column(
        Boolean,
        default=False
    )

    posttest_verified_at: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True
    )

    posttest_score: Mapped[float | None] = mapped_column(Float, nullable=True)

    posttest_completed_at: Mapped[datetime | None] = mapped_column(
        DateTime, nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow
    )


class ModuleProgress(Base):

    __tablename__ = "module_progress"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True
    )

    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id"),
        index=True
    )

    module_number: Mapped[int] = mapped_column(
        Integer
    )

    completed: Mapped[bool] = mapped_column(
        Boolean,
        default=False
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True
    )


class GoogleFormResponse(Base):

    __tablename__ = "google_form_responses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    response_id: Mapped[str] = mapped_column(
        String(255), unique=True, nullable=False
    )

    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id"), index=True
    )

    assessment: Mapped[str] = mapped_column(String(10))

    submitted_at: Mapped[datetime] = mapped_column(DateTime)

    verified_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow
    )


class ParticipantAssessment(Base):
    __tablename__ = "participant_assessments"
    __table_args__ = (
        UniqueConstraint(
            "student_id",
            "assessment_type",
            name="uq_participant_assessment_type",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id"), index=True
    )
    assessment_type: Mapped[str] = mapped_column(String(10), nullable=False)
    section_b_answers: Mapped[dict[str, str]] = mapped_column(JSON, nullable=False)
    section_c_answers: Mapped[dict[str, str]] = mapped_column(JSON, nullable=False)
    demographics_data: Mapped[dict[str, str | list[str]] | None] = mapped_column(
        JSON, nullable=True
    )
    section_b_score: Mapped[int] = mapped_column(Integer, nullable=False)
    section_c_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    total_score: Mapped[int] = mapped_column(Integer, nullable=False)
    completed_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class ParticipantLoginCode(Base):
    __tablename__ = "participant_login_codes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    student_id: Mapped[int] = mapped_column(
        ForeignKey("students.id"), index=True
    )
    code_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
