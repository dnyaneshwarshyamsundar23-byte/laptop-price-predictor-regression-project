import os
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

os.environ["DATABASE_URL"] = "sqlite://"
os.environ["SECRET_KEY"] = "research-flow-tests-only-secret-value-32"
os.environ["CONSENT_SIGNATURE_ENCRYPTION_KEY"] = "test-consent-signature-encryption-key"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import main
from assessment_content import SECTION_B_ANSWER_KEY, public_assessment_questions
from database import SessionLocal
from fastapi import HTTPException
from models import (
    GoogleFormResponse,
    ModuleProgress,
    ParticipantAssessment,
    ParticipantLoginCode,
    Student,
)
from schemas import (
    AssessmentScore,
    ConsentAcceptanceRequest,
    NativeAssessmentSubmission,
    ParticipantDeletionRequest,
    ParticipantLoginRequest,
    SignupRequest,
)
from sqlalchemy import create_engine, inspect, text

SIGNATURE_DATA = (
    "data:image/png;base64,"
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/mk0AAAAASUVORK5CYII="
)


def full_answers(include_demographics=True, section_c_answer="Always (5)"):
    payload = {
        "section_b_answers": dict(SECTION_B_ANSWER_KEY),
        "section_c_answers": {
            question["id"]: section_c_answer
            for question in public_assessment_questions()["section_c"]["questions"]
        },
    }
    if include_demographics:
        payload["demographics"] = {
            "age_range": "20–21 years",
            "gender": "Other",
            "college_name": "Test College",
            "education_level": "Undergraduate (UG)",
            "gym_attendance_duration": "2–3 months",
            "gym_attendance_frequency": "3–4 days/week",
            "workout_session_duration": "30–60 minutes",
            "received_prevention_information": "Yes",
            "information_sources": ["Gym Trainer", "Others"],
            "information_source_other": "College workshop",
        }
    return NativeAssessmentSubmission(
        **payload,
    )


def utcnow_naive():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class ResearchFlowTests(unittest.TestCase):
    def setUp(self):
        main.Base.metadata.drop_all(bind=main.engine)
        main.Base.metadata.create_all(bind=main.engine)
        self.db = SessionLocal()

    def tearDown(self):
        self.db.close()

    def make_student(self):
        student = Student(
            participant_id="opaque-test-value",
            name="Research Participant",
            email="participant@example.com",
            password_hash="unused",
            consent_accepted_at=utcnow_naive(),
            consent_signature_encrypted="encrypted-signature",
        )
        self.db.add(student)
        self.db.commit()
        return student

    def test_signup_and_email_only_login_requires_existing_consent_record(self):
        rejected = SignupRequest(
            name="Research Participant",
            email="participant@example.com",
            consent_accepted=False,
            signature_data=SIGNATURE_DATA,
        )
        with self.assertRaises(HTTPException) as error:
            main.signup(rejected, self.db)
        self.assertEqual(error.exception.status_code, 400)

        accepted = SignupRequest(
            name="Research Participant",
            email="participant@example.com",
            consent_accepted=True,
            signature_data=SIGNATURE_DATA,
        )
        result = main.signup(accepted, self.db)
        student = self.db.query(Student).one()
        self.assertTrue(result["message"])
        self.assertIsNotNone(student.consent_accepted_at)
        self.assertNotEqual(student.consent_signature_encrypted, SIGNATURE_DATA)
        self.assertNotIn("participant_id", result)
        admin_rows = main.get_assessments(self.db)["assessments"]
        self.assertIsNotNone(admin_rows[0]["consent_accepted_at"])
        self.assertNotIn("consent_signature_encrypted", admin_rows[0])

        login = main.participant_login(
            ParticipantLoginRequest(email=student.email),
            self.db,
        )
        self.assertIn("access_token", login)
        with self.assertRaises(HTTPException) as error:
            main.participant_login(
                ParticipantLoginRequest(email="unknown@example.com"),
                self.db,
            )
        self.assertEqual(error.exception.status_code, 401)

        consent_result = main.accept_consent(
            ConsentAcceptanceRequest(
                name="Updated Participant",
                email=student.email,
                consent_accepted=True,
                signature_data=SIGNATURE_DATA,
            ),
            student,
            self.db,
        )
        self.assertTrue(consent_result["accepted"])
        self.assertEqual(student.name, "Updated Participant")

    def test_signature_storage_fails_closed_without_private_key(self):
        request = SignupRequest(
            name="Research Participant",
            email="participant@example.com",
            consent_accepted=True,
            signature_data=SIGNATURE_DATA,
        )
        with patch.dict(
            os.environ,
            {
                "CONSENT_SIGNATURE_ENCRYPTION_KEY": "",
                "SECRET_KEY": "short-test-key",
            },
        ):
            with self.assertRaises(HTTPException) as error:
                main.signup(request, self.db)

        self.assertEqual(error.exception.status_code, 503)
        self.assertEqual(self.db.query(Student).count(), 0)

    def test_existing_database_migration_adds_signature_column(self):
        legacy_engine = create_engine("sqlite://")
        with legacy_engine.begin() as connection:
            connection.execute(text("CREATE TABLE students (id INTEGER PRIMARY KEY)"))
            connection.execute(
                text("CREATE TABLE participant_assessments (id INTEGER PRIMARY KEY)")
            )

        original_engine = main.engine
        main.engine = legacy_engine
        try:
            main.migrate_assessment_columns()
            columns = {
                column["name"]
                for column in inspect(legacy_engine).get_columns("students")
            }
            assessment_columns = {
                column["name"]
                for column in inspect(legacy_engine).get_columns(
                    "participant_assessments"
                )
            }
        finally:
            main.engine = original_engine
            legacy_engine.dispose()

        self.assertIn("consent_signature_encrypted", columns)
        self.assertIn("demographics_data", assessment_columns)

    def test_existing_native_assessment_migrates_practice_score_and_combined_total(self):
        student = self.make_student()
        assessment = ParticipantAssessment(
            student_id=student.id,
            assessment_type="pretest",
            section_b_answers=dict(SECTION_B_ANSWER_KEY),
            section_c_answers={
                question["id"]: "Often (4)"
                for question in public_assessment_questions()["section_c"]["questions"]
            },
            demographics_data=None,
            section_b_score=27,
            section_c_score=None,
            total_score=27,
            completed_at=utcnow_naive(),
        )
        self.db.add(assessment)
        self.db.commit()

        main.migrate_native_assessment_scores()
        self.db.refresh(assessment)
        self.db.refresh(student)

        self.assertEqual(assessment.section_c_score, 120)
        self.assertEqual(assessment.total_score, 147)
        self.assertEqual(student.pretest_score, 147)

    def test_native_assessments_validate_score_and_gate_intervention_and_posttest(self):
        student = self.make_student()
        questions = main.get_assessment_questions("pretest", student, self.db)
        self.assertEqual(len(questions["section_a"]["questions"]), 10)
        self.assertEqual(len(questions["section_b"]["questions"]), 30)
        self.assertEqual(len(questions["section_c"]["questions"]), 30)
        self.assertNotIn("answer_key", str(questions).lower())
        self.assertNotIn("scoring", questions["section_c"])

        posttest_locked_questions = None
        with self.assertRaises(HTTPException):
            posttest_locked_questions = main.get_assessment_questions(
                "posttest", student, self.db
            )
        self.assertIsNone(posttest_locked_questions)

        incomplete = full_answers().model_dump()
        incomplete["section_c_answers"].pop("30")
        with self.assertRaises(HTTPException) as error:
            main.submit_assessment(
                "pretest",
                NativeAssessmentSubmission(**incomplete),
                student,
                self.db,
            )
        self.assertEqual(error.exception.status_code, 422)

        result = main.submit_assessment("pretest", full_answers(), student, self.db)
        self.assertTrue(result["completed"])
        pretest = self.db.query(ParticipantAssessment).filter_by(
            assessment_type="pretest"
        ).one()
        self.assertEqual(pretest.section_b_score, 30)
        self.assertEqual(pretest.section_c_score, 150)
        self.assertEqual(pretest.total_score, 180)
        self.assertEqual(pretest.section_c_answers["30"], "Always (5)")
        self.assertEqual(pretest.demographics_data["college_name"], "Test College")
        self.assertEqual(pretest.demographics_data["information_source_other"], "College workshop")

        with self.assertRaises(HTTPException) as error:
            main.submit_assessment("pretest", full_answers(), student, self.db)
        self.assertEqual(error.exception.status_code, 409)

        participant_data = main.get_student(student, self.db)
        self.assertTrue(participant_data["pretest_completed"])
        self.assertNotIn("pretest_score", participant_data)
        self.assertNotIn("pretest_demographics", participant_data)
        self.assertNotIn("participant_id", participant_data)
        self.assertNotIn("consent_signature_encrypted", participant_data)

        for module_number in range(1, 13):
            progress = main.complete_module(module_number, student, self.db)
        self.assertEqual(progress["completed_modules"], 12)
        self.assertTrue(progress["intervention_completed"])

        posttest_questions = main.get_assessment_questions("posttest", student, self.db)
        self.assertEqual(posttest_questions["assessment_type"], "posttest")
        self.assertNotIn("section_a", posttest_questions)
        post_answers = full_answers(include_demographics=False)
        post_answers.section_b_answers["1"] = "D"
        result = main.submit_assessment("posttest", post_answers, student, self.db)
        self.assertTrue(result["completed"])

        posttest = self.db.query(ParticipantAssessment).filter_by(
            assessment_type="posttest"
        ).one()
        self.assertEqual(posttest.section_b_score, 29)
        self.assertEqual(posttest.section_c_score, 150)
        self.assertEqual(posttest.total_score, 179)
        self.assertIsNone(posttest.demographics_data)
        participant_data = main.get_student(student, self.db)
        self.assertTrue(participant_data["posttest_completed"])
        self.assertNotIn("posttest_score", participant_data)

    def test_posttest_is_locked_until_all_modules_and_answers_must_be_valid(self):
        student = self.make_student()
        with self.assertRaises(HTTPException) as error:
            main.get_assessment_questions("posttest", student, self.db)
        self.assertEqual(error.exception.status_code, 409)

        invalid = full_answers().model_dump()
        invalid["section_b_answers"]["1"] = "Z"
        with self.assertRaises(HTTPException) as error:
            main.submit_assessment(
                "pretest",
                NativeAssessmentSubmission(**invalid),
                student,
                self.db,
            )
        self.assertEqual(error.exception.status_code, 422)

        invalid_demographics = full_answers().model_dump()
        invalid_demographics["demographics"]["information_sources"] = []
        with self.assertRaises(HTTPException) as error:
            main.submit_assessment(
                "pretest",
                NativeAssessmentSubmission(**invalid_demographics),
                student,
                self.db,
            )
        self.assertEqual(error.exception.status_code, 422)

    def test_admin_can_update_score_and_delete_all_participant_records(self):
        student = self.make_student()
        main.submit_assessment("pretest", full_answers(), student, self.db)
        self.db.add(
            ModuleProgress(
                student_id=student.id,
                module_number=1,
                completed=True,
            )
        )
        self.db.add(
            GoogleFormResponse(
                response_id="legacy-delete-test-response",
                student_id=student.id,
                assessment="pretest",
                submitted_at=utcnow_naive(),
            )
        )
        self.db.add(
            ParticipantLoginCode(
                student_id=student.id,
                code_hash="a" * 64,
                created_at=utcnow_naive(),
                expires_at=utcnow_naive() + timedelta(minutes=10),
            )
        )
        self.db.commit()

        score_result = main.update_assessment_score(
            student.id,
            "pretest",
            "b",
            AssessmentScore(score=24),
            self.db,
        )
        self.assertTrue(score_result["message"])
        native_score = self.db.query(ParticipantAssessment).one()
        self.assertEqual(native_score.section_b_score, 24)
        self.assertEqual(native_score.total_score, 174)
        admin_rows = main.get_assessments(self.db)["assessments"]
        self.assertEqual(admin_rows[0]["pretest_score"], 174)
        self.assertEqual(admin_rows[0]["pretest_section_c_score"], 150)
        self.assertEqual(admin_rows[0]["pretest_demographics"]["college_name"], "Test College")
        self.assertEqual(
            admin_rows[0]["pretest_section_c_interpretation"],
            "Good Practice (>75%)",
        )

        main.update_assessment_score(
            student.id,
            "pretest",
            "c",
            AssessmentScore(score=100),
            self.db,
        )
        self.assertEqual(native_score.section_c_score, 100)
        self.assertEqual(native_score.total_score, 124)
        with self.assertRaises(HTTPException) as error:
            main.update_assessment_score(
                student.id,
                "pretest",
                "c",
                AssessmentScore(score=29),
                self.db,
            )
        self.assertEqual(error.exception.status_code, 422)

        with self.assertRaises(HTTPException) as error:
            main.delete_participant(
                student.id,
                ParticipantDeletionRequest(email_confirmation="wrong@example.com"),
                self.db,
            )
        self.assertEqual(error.exception.status_code, 400)
        self.assertIsNotNone(self.db.get(Student, student.id))

        result = main.delete_participant(
            student.id,
            ParticipantDeletionRequest(email_confirmation=student.email),
            self.db,
        )
        self.assertTrue(result["deleted"])
        self.assertIsNone(self.db.get(Student, student.id))
        self.assertEqual(self.db.query(ModuleProgress).count(), 0)
        self.assertEqual(self.db.query(GoogleFormResponse).count(), 0)
        self.assertEqual(self.db.query(ParticipantAssessment).count(), 0)
        self.assertEqual(self.db.query(ParticipantLoginCode).count(), 0)


if __name__ == "__main__":
    unittest.main()
