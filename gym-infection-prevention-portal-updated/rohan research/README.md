# Gym Infection Prevention Research Portal

## Stack
- Frontend: React + Vite
- Backend: FastAPI
- Database: PostgreSQL on Render; SQLite for local development
- Participant sign-in: email only; participant IDs and scores are not exposed in participant pages
- Admin access: separate credentials configured through environment variables

## Participant workflow
1. Before login or signup, review the in-site consent summary. Enter your name and email, draw your signature, and check **I agree and continue**. The server records the consent timestamp and stores the signature encrypted with the participant record.
2. Register or sign in with the consent email. Participants do not create or enter a password or participant ID. Login requires only the registered email address.
3. Complete the native website pre-test. It contains only Sections B and C of the supplied questionnaire. The backend validates every answer and records the submission before unlocking the intervention.
4. Complete all 12 intervention modules. The post-test then unlocks immediately and uses the same Sections B and C questions.
5. Scores are calculated and saved on the server, linked to the participant's internal database record. Participants can see completion status and module progress, but never scores.

## Native assessment content and scoring

The questionnaire wording, order, and answer choices are reproduced from Sections B and C of the source form; Section A is not included. Section B is scored on the server using the supplied answer key: one point per correct answer, zero for an incorrect answer, maximum 30. Section C is stored with the submission as a survey and has no score weight. The total score equals the Section B score. Both sections require an answer to every question.

The API does not return answer keys, responses, or scores to participants. Authenticated administrators can view and update the 0–30 score in the admin area. The native submission, section answers, scores, and completion timestamp are stored in the database with the participant's internal record ID.

## Email-only participant sign-in

Participant email addresses are not verified during login. Anyone who knows a registered participant's email can access that account and its progress. This was chosen for simplicity at the user's request; it is not suitable where verified identity or stronger privacy is required.

## Admin access and participant deletion

Set `ADMIN_EMAIL` and a strong `ADMIN_PASSWORD` in the backend environment (`backend/.env` locally or the API service's environment settings on Render). Use **Admin login** on the portal. The protected admin page shows participant names, emails, consent dates, and assessment dates; admins can enter or edit Section B/total scores. Section C is not scored. Consent signatures are never returned by participant or admin listing APIs.

An administrator can permanently delete a participant by typing the participant's email in the confirmation dialog. The server deletes the participant, consent and encrypted signature, native assessment answers and scores, module progress, and any retained legacy records in one operation. This cannot be undone. Hosted database snapshots or backups, if retained by the provider, follow that provider's retention policy.

## Run locally

### Backend
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

Set `SECRET_KEY`, `CONSENT_SIGNATURE_ENCRYPTION_KEY` (a separate private random value), `ADMIN_EMAIL`, and `ADMIN_PASSWORD` in `backend/.env`. Signature encryption is authenticated; retain its key while signed-consent records must remain protected. Without `DATABASE_URL`, the API uses `backend/research.db`.

### Frontend
```bash
cd frontend
npm install
npm run dev
```

The local API URL defaults to `http://127.0.0.1:8000/api`; set `VITE_API_URL` in `frontend/.env` only if the API runs elsewhere.

## Deploy to Render

The Blueprint is `render.yaml`. It creates a React static site, FastAPI service, and PostgreSQL database. The current free database is temporary and expires; use demo data only, and do not store real participant records there. Upgrade to persistent hosting before collecting or relying on research data.

For the deployed API, set admin credentials and `CONSENT_SIGNATURE_ENCRYPTION_KEY` in Render's environment settings. Keep all secrets private and do not commit them. Native assessment submissions do not depend on Google Forms or an external verification webhook.
