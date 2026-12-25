import os
import hmac
import secrets
from datetime import datetime
from dotenv import load_dotenv

from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select, inspect, text
from sqlalchemy.orm import Session

load_dotenv()

from database import engine, get_db, Base
from models import Student, ModuleProgress
from schemas import SignupRequest, LoginRequest, AdminLoginRequest, AssessmentSubmission, AssessmentScore
from auth import (
    hash_password,
    create_access_token,
    create_admin_access_token,
    get_current_student,
    get_current_admin,
)

Base.metadata.create_all(bind=engine)

# Lightweight migration for existing SQLite installations.
def migrate_assessment_columns():
    inspector = inspect(engine)
    columns = {column["name"] for column in inspector.get_columns("students")}
    additions = {
        "pretest_score": "FLOAT",
        "pretest_completed_at": "DATETIME",
        "posttest_score": "FLOAT",
        "posttest_completed_at": "DATETIME",
    }
    with engine.begin() as connection:
        for name, sql_type in additions.items():
            if name not in columns:
                connection.execute(text(f"ALTER TABLE students ADD COLUMN {name} {sql_type}"))

migrate_assessment_columns()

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
    participant_id = data.participant_id.strip().upper()
    email = data.email.lower().strip()
    name = data.name.strip()

    if len(name) < 2:
        raise HTTPException(status_code=400, detail="Please enter a valid name.")

    if len(participant_id) < 2:
        raise HTTPException(
            status_code=400, detail="Please enter a valid participant ID."
        )

    existing_participant = db.scalar(
        select(Student).where(Student.participant_id == participant_id)
    )
    if existing_participant:
        raise HTTPException(status_code=409, detail="Participant ID already exists.")

    existing_email = db.scalar(
        select(Student).where(Student.email == email)
    )
    if existing_email:
        raise HTTPException(status_code=409, detail="Email already registered.")

    student = Student(
        participant_id=participant_id,
        name=name,
        email=email,
        password_hash=hash_password(secrets.token_urlsafe(32)),
    )
    db.add(student)
    db.commit()
    db.refresh(student)

    return {
        "message": "Account created successfully.",
        "participant_id": student.participant_id,
    }


@app.post("/api/auth/login")
def login(data: LoginRequest, db: Session = Depends(get_db)):
    email = data.email.lower().strip()

    student = db.scalar(select(Student).where(Student.email == email))
    if not student:
        raise HTTPException(
            status_code=401,
            detail="No participant account was found for this email.",
        )

    return {
        "access_token": create_access_token(student),
        "token_type": "bearer",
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
    post_test_available = student.intervention_completed

    modules = db.scalars(
        select(ModuleProgress)
        .where(ModuleProgress.student_id == student.id)
        .order_by(ModuleProgress.module_number)
    ).all()

    completed_modules = [
        module.module_number for module in modules if module.completed
    ]

    return {
        "name": student.name,
        "email": student.email,
        "pretest_completed": student.pretest_completed,
        "pretest_completed_at": student.pretest_completed_at.isoformat() if student.pretest_completed_at else None,
        "intervention_completed": student.intervention_completed,
        "intervention_completed_at": (
            student.intervention_completed_at.isoformat()
            if student.intervention_completed_at
            else None
        ),
        "posttest_completed": student.posttest_completed,
        "posttest_completed_at": student.posttest_completed_at.isoformat() if student.posttest_completed_at else None,
        "post_test_available": post_test_available,
        "completed_modules": completed_modules,
    }


@app.post("/api/research/pretest-complete")
def complete_pretest(
    data: AssessmentSubmission,
    student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    if not data.submitted:
        raise HTTPException(status_code=400, detail="Confirm form submission first.")
    if not student.pretest_completed:
        student.pretest_completed = True
        student.pretest_completed_at = datetime.utcnow()
        db.commit()
    return {"message": "Pre-test completion recorded."}


@app.post("/api/research/module/{module_number}")
def complete_module(
    module_number: int,
    student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    if not student.pretest_completed:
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
            existing.completed_at = datetime.utcnow()
    else:
        db.add(
            ModuleProgress(
                student_id=student.id,
                module_number=module_number,
                completed=True,
                completed_at=datetime.utcnow(),
            )
        )

    db.commit()

    completed_count = db.query(ModuleProgress).filter(
        ModuleProgress.student_id == student.id,
        ModuleProgress.completed.is_(True),
    ).count()

    if completed_count >= 12 and not student.intervention_completed:
        student.intervention_completed = True
        student.intervention_completed_at = datetime.utcnow()
        db.commit()

    return {
        "message": "Module completion recorded.",
        "completed_modules": completed_count,
        "intervention_completed": student.intervention_completed,
    }


@app.post("/api/research/posttest-complete")
def complete_posttest(
    data: AssessmentSubmission,
    student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
):
    if not data.submitted:
        raise HTTPException(status_code=400, detail="Confirm form submission first.")
    if not student.intervention_completed:
        raise HTTPException(
            status_code=400,
            detail="Intervention has not been completed.",
        )

    if not student.posttest_completed:
        student.posttest_completed = True
        student.posttest_completed_at = datetime.utcnow()
        db.commit()
    return {"message": "Post-test completion recorded."}


@app.get("/api/admin/assessments")
def get_assessments(
    admin: str = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    students = db.scalars(select(Student).order_by(Student.name)).all()
    return {
        "assessments": [
            {
                "id": student.id,
                "name": student.name,
                "email": student.email,
                "pretest_score": student.pretest_score,
                "pretest_completed_at": student.pretest_completed_at.isoformat() if student.pretest_completed_at else None,
                "posttest_score": student.posttest_score,
                "posttest_completed_at": student.posttest_completed_at.isoformat() if student.posttest_completed_at else None,
            }
            for student in students
        ]
    }


@app.patch("/api/admin/assessments/{student_id}/{assessment}")
def update_assessment_score(
    student_id: int,
    assessment: str,
    data: AssessmentScore,
    admin: str = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    if assessment not in {"pretest", "posttest"}:
        raise HTTPException(status_code=400, detail="Assessment must be pretest or posttest.")
    student = db.get(Student, student_id)
    if not student:
        raise HTTPException(status_code=404, detail="Participant was not found.")
    if assessment == "pretest":
        if not student.pretest_completed:
            raise HTTPException(status_code=400, detail="Participant has not completed the pre-test.")
        student.pretest_score = data.score
    else:
        if not student.posttest_completed:
            raise HTTPException(status_code=400, detail="Participant has not completed the post-test.")
        student.posttest_score = data.score
    db.commit()
    return {"message": "Assessment score saved."}
