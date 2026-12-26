import base64
import hashlib
import os
import hmac
import secrets
from datetime import datetime, timezone
from cryptography.fernet import Fernet
from dotenv import load_dotenv

from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select, inspect, text, func, delete
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

load_dotenv()

from database import engine, get_db, Base, SessionLocal
from models import (
    GoogleFormResponse,
    ModuleProgress,
    ParticipantAssessment,
    ParticipantLoginCode,
    Student,
)
from schemas import (
    SignupRequest,
    ConsentAcceptanceRequest,
    AdminLoginRequest,
    AssessmentScore,
    NativeAssessmentSubmission,
    ParticipantDeletionRequest,
    ParticipantLoginRequest,
)
from assessment_content import (
    SECTION_A_FIELDS,
    SECTION_B_ANSWER_KEY,
    SECTION_B_CHOICE_IDS,
    SECTION_B_QUESTION_IDS,
    SECTION_C_CHOICE_LABELS,
    SECTION_C_INTERPRETATIONS,
    SECTION_C_QUESTION_IDS,
    SECTION_C_SCORE_VALUES,
    public_demographic_questions,
    public_assessment_questions,
)
from auth import (
    hash_password,
    create_access_token,
    create_admin_access_token,
    get_current_student,
    get_current_admin,
)

Base.metadata.create_all(bind=engine)

# Lightweight migration for existing SQLite and PostgreSQL installations.
def migrate_assessment_columns():
    inspector = inspect(engine)
    columns = {column["name"] for column in inspector.get_columns("students")}
    additions = {
        "pretest_score": "FLOAT",
        "pretest_completed_at": "TIMESTAMP",
        "posttest_score": "FLOAT",
        "posttest_completed_at": "TIMESTAMP",
        "consent_accepted_at": "TIMESTAMP",
        "consent_signature_encrypted": "TEXT",
        "pretest_verified_at": "TIMESTAMP",
        "posttest_verified_at": "TIMESTAMP",
    }
    with engine.begin() as connection:
        for name, sql_type in additions.items():
            if name not in columns:
                connection.execute(text(f"ALTER TABLE students ADD COLUMN {name} {sql_type}"))
        if inspect(connection).has_table("participant_assessments"):
            assessment_columns = {
                column["name"]
                for column in inspect(connection).get_columns(
                    "participant_assessments"
                )
            }
            if "demographics_data" not in assessment_columns:
                json_type = ParticipantAssessment.__table__.c.demographics_data.type
                sql_type = json_type.compile(dialect=connection.dialect)
                connection.execute(
                    text(
                        "ALTER TABLE participant_assessments "
                        f"ADD COLUMN demographics_data {sql_type}"
                    )
                )

migrate_assessment_columns()


def migrate_native_assessment_scores():
    with SessionLocal() as db:
        assessments = db.scalars(
            select(ParticipantAssessment).where(
                ParticipantAssessment.section_c_score.is_(None)
            )
        ).all()
        for assessment in assessments:
            section_c_score = sum(
                SECTION_C_SCORE_VALUES[assessment.section_c_answers[question_id]]
                for question_id in SECTION_C_QUESTION_IDS
            )
            assessment.section_c_score = section_c_score
            assessment.total_score = assessment.section_b_score + section_c_score
            student = db.get(Student, assessment.student_id)
            if student:
                setattr(
                    student,
                    f"{assessment.assessment_type}_score",
                    assessment.total_score,
                )
        db.commit()


migrate_native_assessment_scores()


def utc_now_naive() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def encrypt_consent_signature(signature_data: str) -> str:
    secret = os.getenv("CONSENT_SIGNATURE_ENCRYPTION_KEY", "").strip()
    if not secret:
        secret = os.getenv("SECRET_KEY", "").strip()
    if len(secret) < 32:
        raise HTTPException(
            status_code=503,
            detail="Secure consent-signature storage is not configured.",
        )
    if secret == "dev-only-change-this-secret-before-deployment":
        raise HTTPException(
            status_code=503,
            detail="Configure a private key before storing consent signatures.",
        )

    signature_base64 = signature_data.partition(",")[2]
    signature_bytes = base64.b64decode(signature_base64, validate=True)
    derived_key = hmac.new(
        secret.encode("utf-8"),
        b"gym-infection-prevention-consent-signature-v1",
        hashlib.sha256,
    ).digest()
    fernet_key = base64.urlsafe_b64encode(derived_key)
    return Fernet(fernet_key).encrypt(signature_bytes).decode("ascii")


def save_participant_consent(student: Student, data: ConsentAcceptanceRequest):
    if not data.consent_accepted:
        raise HTTPException(status_code=400, detail="Accept the informed consent first.")
    if data.email.lower().strip() != student.email.lower().strip():
        raise HTTPException(status_code=400, detail="Consent email must match the participant account.")

    name = data.name.strip()
    if len(name) < 2:
        raise HTTPException(status_code=400, detail="Please enter a valid participant name.")
    student.name = name
    student.consent_accepted_at = utc_now_naive()
    student.consent_signature_encrypted = encrypt_consent_signature(
        data.signature_data
    )


app = FastAPI(
    title="Gym Infection Prevention Research API",
    version="1.2.0",
)

allowed_origins = os.getenv(
    "ALLOWED_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173,http://localhost:5177,http://127.0.0.1:5177",
).split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in allowed_origins],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def root():
    return {"message": "Gym Infection Prevention Research API is running."}


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.post("/api/auth/signup")
def signup(data: SignupRequest, db: Session = Depends(get_db)):
    if not data.consent_accepted:
        raise HTTPException(status_code=400, detail="Accept the informed consent form first.")

    email = data.email.lower().strip()
    name = data.name.strip()

    if len(name) < 2:
        raise HTTPException(status_code=400, detail="Please enter a valid name.")

    existing_email = db.scalar(
        select(Student).where(func.lower(func.trim(Student.email)) == email)
    )
    if existing_email:
        raise HTTPException(status_code=409, detail="Email already registered.")

    student = Student(
        participant_id=secrets.token_hex(16),
        name=name,
        email=email,
        password_hash=hash_password(secrets.token_urlsafe(32)),
        consent_accepted_at=utc_now_naive(),
        consent_signature_encrypted=encrypt_consent_signature(
            data.signature_data
        ),
    )
    db.add(student)
    db.commit()
    db.refresh(student)

    return {
        "message": "Account created successfully.",
    }


@app.post("/api/auth/login")
def participant_login(
    data: ParticipantLoginRequest,
    db: Session = Depends(get_db),
):
    email = data.email.lower().strip()
    student = db.scalar(
        select(Student).where(func.lower(func.trim(Student.email)) == email)
    )
    if (
        not student
        or not student.consent_accepted_at
        or not student.consent_signature_encrypted
    ):
        raise HTTPException(
            status_code=401,
            detail="No consented participant account was found. Register first.",
        )
    return {
        "access_token": create_access_token(student),
        "token_type": "bearer",
    }


@app.post("/api/research/consent")
def accept_consent(
    data: ConsentAcceptanceRequest,
    student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    save_participant_consent(student, data)
    db.commit()
    return {
        "accepted": True,
        "accepted_at": student.consent_accepted_at.isoformat(),
    }


@app.post("/api/auth/admin-login")
def admin_login(data: AdminLoginRequest):
    configured_email = os.getenv("ADMIN_EMAIL", "").strip().lower()
    configured_password = os.getenv("ADMIN_PASSWORD", "")
    if (
        not configured_email
        or not configured_password
        or data.email.lower().strip() != configured_email
        or not hmac.compare_digest(data.password, configured_password)
    ):
        raise HTTPException(status_code=401, detail="Incorrect admin credentials.")
    return {
        "access_token": create_admin_access_token(configured_email),
        "token_type": "bearer",
    }


@app.get("/api/me")
def get_student(
    student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    modules = db.scalars(
        select(ModuleProgress)
        .where(ModuleProgress.student_id == student.id)
        .order_by(ModuleProgress.module_number)
    ).all()

    completed_modules = [
        module.module_number for module in modules if module.completed
    ]
    assessments = db.scalars(
        select(ParticipantAssessment).where(
            ParticipantAssessment.student_id == student.id
        )
    ).all()
    assessments_by_type = {item.assessment_type: item for item in assessments}
    pretest = assessments_by_type.get("pretest")
    posttest = assessments_by_type.get("posttest")
    intervention_completed = pretest is not None and len(
        set(completed_modules).intersection(range(1, 13))
    ) == 12

    return {
        "name": student.name,
        "email": student.email,
        "pretest_completed": pretest is not None,
        "pretest_completed_at": pretest.completed_at.isoformat() if pretest else None,
        "intervention_completed": intervention_completed,
        "intervention_completed_at": (
            student.intervention_completed_at.isoformat()
            if intervention_completed and student.intervention_completed_at
            else None
        ),
        "posttest_completed": posttest is not None,
        "posttest_completed_at": posttest.completed_at.isoformat() if posttest else None,
        "post_test_available": intervention_completed and posttest is None,
        "completed_modules": completed_modules,
    }


def validate_assessment_type(assessment_type: str) -> None:
    if assessment_type not in {"pretest", "posttest"}:
        raise HTTPException(
            status_code=400,
            detail="Assessment must be pretest or posttest.",
        )


def validate_answer_set(
    answers: dict[str, str],
    expected_ids: tuple[str, ...],
    allowed_choices: tuple[str, ...],
    section_name: str,
) -> None:
    if set(answers) != set(expected_ids):
        raise HTTPException(
            status_code=422,
            detail=f"Answer every required question in {section_name}.",
        )
    if any(answer not in allowed_choices for answer in answers.values()):
        raise HTTPException(
            status_code=422,
            detail=f"Choose a valid option for every question in {section_name}.",
        )


def validate_demographics(
    demographics: dict[str, str | list[str]] | None,
) -> dict[str, str | list[str]]:
    expected_fields = {
        "age_range",
        "gender",
        "college_name",
        "education_level",
        "gym_attendance_duration",
        "gym_attendance_frequency",
        "workout_session_duration",
        "received_prevention_information",
        "information_sources",
        "information_source_other",
    }
    if demographics is None or set(demographics) != expected_fields:
        raise HTTPException(
            status_code=422,
            detail="Complete every required Section A demographic field.",
        )

    choice_fields = (
        "age_range",
        "gender",
        "education_level",
        "gym_attendance_duration",
        "gym_attendance_frequency",
        "workout_session_duration",
        "received_prevention_information",
    )
    for field in choice_fields:
        value = demographics[field]
        if (
            not isinstance(value, str)
            or value not in SECTION_A_FIELDS[field][1]
        ):
            raise HTTPException(
                status_code=422,
                detail=f"Choose a valid answer for {SECTION_A_FIELDS[field][0]}.",
            )

    college_name = demographics["college_name"]
    if not isinstance(college_name, str) or not college_name.strip():
        raise HTTPException(
            status_code=422,
            detail="Enter the participant's college name.",
        )

    sources = demographics["information_sources"]
    allowed_sources = set(SECTION_A_FIELDS["information_sources"][1])
    if (
        not isinstance(sources, list)
        or len(sources) != len(set(sources))
        or any(not isinstance(source, str) or source not in allowed_sources for source in sources)
    ):
        raise HTTPException(
            status_code=422,
            detail="Choose valid sources of information.",
        )

    other_source = demographics["information_source_other"]
    if not isinstance(other_source, str):
        raise HTTPException(
            status_code=422,
            detail="Specify the other information source as text.",
        )
    if demographics["received_prevention_information"] == "Yes":
        if not sources:
            raise HTTPException(
                status_code=422,
                detail="Select at least one source of information.",
            )
        if "Others" in sources and not other_source.strip():
            raise HTTPException(
                status_code=422,
                detail="Specify the other information source.",
            )
        if "Others" not in sources and other_source.strip():
            raise HTTPException(
                status_code=422,
                detail="Only specify another source when Others is selected.",
            )
    elif sources or other_source.strip():
        raise HTTPException(
            status_code=422,
            detail="Information sources can only be provided when the answer is Yes.",
        )

    return {
        **demographics,
        "college_name": college_name.strip(),
        "information_source_other": other_source.strip(),
    }


def completed_module_count(student_id: int, db: Session) -> int:
    return db.scalar(
        select(func.count(func.distinct(ModuleProgress.module_number))).where(
            ModuleProgress.student_id == student_id,
            ModuleProgress.completed.is_(True),
            ModuleProgress.module_number >= 1,
            ModuleProgress.module_number <= 12,
        )
    ) or 0


@app.get("/api/research/assessments/{assessment_type}/questions")
def get_assessment_questions(
    assessment_type: str,
    student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    validate_assessment_type(assessment_type)
    if assessment_type == "pretest":
        if db.scalar(
            select(ParticipantAssessment.id).where(
                ParticipantAssessment.student_id == student.id,
                ParticipantAssessment.assessment_type == "pretest",
            )
        ):
            raise HTTPException(status_code=409, detail="The pre-test is already complete.")
    else:
        has_pretest = db.scalar(
            select(ParticipantAssessment.id).where(
                ParticipantAssessment.student_id == student.id,
                ParticipantAssessment.assessment_type == "pretest",
            )
        )
        if not has_pretest or completed_module_count(student.id, db) != 12:
            raise HTTPException(
                status_code=409,
                detail="Complete the pre-test and all intervention modules first.",
            )

    questions = {
        "assessment_type": assessment_type,
        **public_assessment_questions(),
    }
    if assessment_type == "pretest":
        questions["section_a"] = public_demographic_questions()
    return questions


@app.post("/api/research/assessments/{assessment_type}/submit")
def submit_assessment(
    assessment_type: str,
    data: NativeAssessmentSubmission,
    student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    validate_assessment_type(assessment_type)
    demographics = None
    if assessment_type == "pretest":
        demographics = validate_demographics(data.demographics)
    elif data.demographics is not None:
        raise HTTPException(
            status_code=422,
            detail="Section A demographics are collected with the pre-test only.",
        )
    validate_answer_set(
        data.section_b_answers,
        SECTION_B_QUESTION_IDS,
        SECTION_B_CHOICE_IDS,
        "Section B",
    )
    validate_answer_set(
        data.section_c_answers,
        SECTION_C_QUESTION_IDS,
        SECTION_C_CHOICE_LABELS,
        "Section C",
    )

    existing = db.scalar(
        select(ParticipantAssessment.id).where(
            ParticipantAssessment.student_id == student.id,
            ParticipantAssessment.assessment_type == assessment_type,
        )
    )
    if existing:
        raise HTTPException(status_code=409, detail="This assessment was already submitted.")

    if assessment_type == "posttest":
        has_pretest = db.scalar(
            select(ParticipantAssessment.id).where(
                ParticipantAssessment.student_id == student.id,
                ParticipantAssessment.assessment_type == "pretest",
            )
        )
        if not has_pretest or completed_module_count(student.id, db) != 12:
            raise HTTPException(
                status_code=409,
                detail="Complete the pre-test and all intervention modules before the post-test.",
            )

    section_b_score = sum(
        data.section_b_answers[question_id] == correct_answer
        for question_id, correct_answer in SECTION_B_ANSWER_KEY.items()
    )
    section_c_score = sum(
        SECTION_C_SCORE_VALUES[data.section_c_answers[question_id]]
        for question_id in SECTION_C_QUESTION_IDS
    )
    completed_at = utc_now_naive()
    submission = ParticipantAssessment(
        student_id=student.id,
        assessment_type=assessment_type,
        section_b_answers=data.section_b_answers,
        section_c_answers=data.section_c_answers,
        demographics_data=demographics,
        section_b_score=section_b_score,
        section_c_score=section_c_score,
        total_score=section_b_score + section_c_score,
        completed_at=completed_at,
    )
    if assessment_type == "pretest":
        student.pretest_completed = True
        student.pretest_completed_at = completed_at
        student.pretest_score = submission.total_score
    else:
        student.posttest_completed = True
        student.posttest_completed_at = completed_at
        student.posttest_score = submission.total_score

    db.add(submission)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="This assessment was already submitted.",
        ) from error

    return {
        "message": f"{assessment_type.capitalize()} submitted successfully.",
        "completed": True,
        "completed_at": completed_at.isoformat(),
    }


@app.post("/api/research/module/{module_number}")
def complete_module(
    module_number: int,
    student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    has_pretest = db.scalar(
        select(ParticipantAssessment.id).where(
            ParticipantAssessment.student_id == student.id,
            ParticipantAssessment.assessment_type == "pretest",
        )
    )
    if not has_pretest:
        raise HTTPException(
            status_code=400,
            detail="Complete the pre-test first.",
        )

    if module_number < 1 or module_number > 12:
        raise HTTPException(
            status_code=400,
            detail="Invalid module number.",
        )

    existing = db.scalar(
        select(ModuleProgress).where(
            ModuleProgress.student_id == student.id,
            ModuleProgress.module_number == module_number,
        )
    )

    if existing:
        existing.completed = True
        if existing.completed_at is None:
            existing.completed_at = utc_now_naive()
    else:
        db.add(
            ModuleProgress(
                student_id=student.id,
                module_number=module_number,
                completed=True,
                completed_at=utc_now_naive(),
            )
        )

    db.commit()

    completed_count = completed_module_count(student.id, db)

    if completed_count >= 12 and not student.intervention_completed:
        student.intervention_completed = True
        student.intervention_completed_at = utc_now_naive()
        db.commit()

    return {
        "message": "Module completion recorded.",
        "completed_modules": completed_count,
        "intervention_completed": completed_count == 12,
    }


@app.get(
    "/api/admin/assessments",
    dependencies=[Depends(get_current_admin)],
)
def get_assessments(db: Session = Depends(get_db)):
    students = db.scalars(select(Student).order_by(Student.name)).all()
    native_assessments = db.scalars(select(ParticipantAssessment)).all()
    by_student_and_type = {
        (assessment.student_id, assessment.assessment_type): assessment
        for assessment in native_assessments
    }

    def public_score(student: Student, assessment_type: str):
        assessment = by_student_and_type.get((student.id, assessment_type))
        if assessment:
            return assessment.total_score
        return getattr(student, f"{assessment_type}_score")

    def practice_interpretation(score: int | None):
        if score is None:
            return None
        for maximum, label in SECTION_C_INTERPRETATIONS:
            if score <= maximum:
                return label
        return None

    return {
        "assessments": [
            {
                "id": student.id,
                "name": student.name,
                "email": student.email,
                "consent_accepted_at": (
                    student.consent_accepted_at.isoformat()
                    if student.consent_accepted_at
                    else None
                ),
                "pretest_score": public_score(student, "pretest"),
                "pretest_section_b_score": (
                    by_student_and_type[(student.id, "pretest")].section_b_score
                    if (student.id, "pretest") in by_student_and_type
                    else student.pretest_score
                ),
                "pretest_section_c_score": (
                    by_student_and_type[(student.id, "pretest")].section_c_score
                    if (student.id, "pretest") in by_student_and_type
                    else None
                ),
                "pretest_section_c_interpretation": practice_interpretation(
                    by_student_and_type[(student.id, "pretest")].section_c_score
                    if (student.id, "pretest") in by_student_and_type
                    else None
                ),
                "pretest_demographics": (
                    by_student_and_type[(student.id, "pretest")].demographics_data
                    if (student.id, "pretest") in by_student_and_type
                    else None
                ),
                "pretest_completed_at": (
                    by_student_and_type[(student.id, "pretest")].completed_at.isoformat()
                    if (student.id, "pretest") in by_student_and_type
                    else student.pretest_completed_at.isoformat()
                    if student.pretest_completed_at
                    else None
                ),
                "posttest_score": public_score(student, "posttest"),
                "posttest_section_b_score": (
                    by_student_and_type[(student.id, "posttest")].section_b_score
                    if (student.id, "posttest") in by_student_and_type
                    else student.posttest_score
                ),
                "posttest_section_c_score": (
                    by_student_and_type[(student.id, "posttest")].section_c_score
                    if (student.id, "posttest") in by_student_and_type
                    else None
                ),
                "posttest_section_c_interpretation": practice_interpretation(
                    by_student_and_type[(student.id, "posttest")].section_c_score
                    if (student.id, "posttest") in by_student_and_type
                    else None
                ),
                "posttest_completed_at": (
                    by_student_and_type[(student.id, "posttest")].completed_at.isoformat()
                    if (student.id, "posttest") in by_student_and_type
                    else student.posttest_completed_at.isoformat()
                    if student.posttest_completed_at
                    else None
                ),
            }
            for student in students
        ]
    }


@app.patch(
    "/api/admin/assessments/{student_id}/{assessment}/{section}",
    dependencies=[Depends(get_current_admin)],
)
def update_assessment_score(
    student_id: int,
    assessment: str,
    section: str,
    data: AssessmentScore,
    db: Session = Depends(get_db),
):
    if assessment not in {"pretest", "posttest"}:
        raise HTTPException(status_code=400, detail="Assessment must be pretest or posttest.")
    if section not in {"b", "c"}:
        raise HTTPException(status_code=400, detail="Section must be b or c.")
    if section == "b" and data.score > 30:
        raise HTTPException(status_code=422, detail="Section B score must be between 0 and 30.")
    if section == "c" and not 30 <= data.score <= 150:
        raise HTTPException(status_code=422, detail="Section C score must be between 30 and 150.")
    student = db.get(Student, student_id)
    if not student:
        raise HTTPException(status_code=404, detail="Participant was not found.")
    if assessment == "pretest":
        if not student.pretest_completed:
            raise HTTPException(status_code=400, detail="Participant has not completed the pre-test.")
    else:
        if not student.posttest_completed:
            raise HTTPException(status_code=400, detail="Participant has not completed the post-test.")
    native_assessment = db.scalar(
        select(ParticipantAssessment).where(
            ParticipantAssessment.student_id == student.id,
            ParticipantAssessment.assessment_type == assessment,
        )
    )
    if native_assessment:
        if section == "b":
            native_assessment.section_b_score = data.score
        else:
            native_assessment.section_c_score = data.score
        native_assessment.total_score = (
            native_assessment.section_b_score + native_assessment.section_c_score
        )
        setattr(student, f"{assessment}_score", native_assessment.total_score)
    elif section == "b":
        setattr(student, f"{assessment}_score", data.score)
    else:
        raise HTTPException(
            status_code=400,
            detail="Section C scores can only be updated for a native assessment record.",
        )
    db.commit()
    return {"message": "Assessment score saved."}


@app.delete(
    "/api/admin/participants/{student_id}",
    dependencies=[Depends(get_current_admin)],
)
def delete_participant(
    student_id: int,
    data: ParticipantDeletionRequest,
    db: Session = Depends(get_db),
):
    student = db.get(Student, student_id)
    if not student:
        raise HTTPException(status_code=404, detail="Participant was not found.")
    if not hmac.compare_digest(
        data.email_confirmation.strip().lower(),
        student.email.strip().lower(),
    ):
        raise HTTPException(
            status_code=400,
            detail="Enter the participant's email address to confirm permanent deletion.",
        )

    db.execute(delete(ModuleProgress).where(ModuleProgress.student_id == student.id))
    db.execute(
        delete(GoogleFormResponse).where(
            GoogleFormResponse.student_id == student.id
        )
    )
    db.execute(
        delete(ParticipantAssessment).where(
            ParticipantAssessment.student_id == student.id
        )
    )
    db.execute(
        delete(ParticipantLoginCode).where(
            ParticipantLoginCode.student_id == student.id
        )
    )
    db.delete(student)
    db.commit()
    return {"deleted": True}
