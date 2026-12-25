# Gym Infection Prevention Research Portal

## Stack
- Frontend: React + Vite
- Backend: FastAPI
- Database: SQLite + SQLAlchemy
- Authentication: email-only participant access + JWT; separate environment-configured admin login

## Participant workflow
1. Scan the QR code and open the portal.
2. Register with a name, participant ID and email, then log in with the email address. Only the pre-test is available initially.
3. Complete the supplied Google Form and confirm submission in the portal. The portal stores the completion timestamp.
4. The educational intervention becomes available permanently after pre-test completion. Participants can return to the intervention and see saved progress across all 12 modules.
5. After all 12 modules are complete, the post-test unlocks immediately.
6. Complete the post-test and confirm submission. The portal stores the completion timestamp.

**Important verification limitation:** participant sign-in uses email only, as requested. A normal embedded Google Form does not expose its submission event or response score to this website. Participants confirm submission in the portal; an administrator enters the score in the protected admin view after checking the form response. Scores are available only to the admin and are stored with each participant record.

## Assessment form
The supplied form URL is configured as the participant-facing `/viewform` URL and is used for both the pre-test and post-test.

## Admin access
Set `ADMIN_EMAIL` and a strong `ADMIN_PASSWORD` in `backend/.env` before running the API. Use the Admin login link on the participant login page to view participant names, emails, pre-test scores and post-test scores. Participant accounts do not use passwords.

## Run backend
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

## Run frontend
```bash
cd frontend
npm install
# Copy .env.example to .env
npm run dev
```

Set a strong `SECRET_KEY` and production `ALLOWED_ORIGINS` before deployment.

## Deploy to Render
1. Push this repository to GitHub.
2. In Render, create a Blueprint and select `gym-infection-prevention-portal-updated/rohan research/render.yaml`.
3. Enter `ADMIN_EMAIL` and a strong `ADMIN_PASSWORD` when prompted, then apply the Blueprint.
4. Open the frontend at `https://gym-infection-prevention-portal.onrender.com`.

The Blueprint creates a React static site, FastAPI service, and PostgreSQL database. The database and API use Render's free plans, which are suitable for a temporary demo only: the free database expires and the free API may sleep. Do not store real participant records there. Upgrade to persistent paid hosting before collecting or relying on research data. The API's PostgreSQL connection is configured through `DATABASE_URL`; local development continues to use SQLite when that variable is unset.
