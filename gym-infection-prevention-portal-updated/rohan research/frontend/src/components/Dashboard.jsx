import { useState } from "react";
import PostTestReminder from "./PostTestReminder";
import { api } from "../api";

// The supplied Google Form is used as the participant-facing pre-test.
const PRE_TEST_URL = "https://docs.google.com/forms/d/1iKyLIwypm7TfuxminL2Pns9Aojf5kGSAjkmddNgBFSY/viewform?embedded=true";
const POST_TEST_URL = PRE_TEST_URL;

export default function Dashboard({ student, onRefresh, onIntervention, onLogout }) {
  const [assessment, setAssessment] = useState(null);
  const [formSubmitted, setFormSubmitted] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  function openAssessment(type) {
    setFormSubmitted(false);
    setError("");
    setAssessment(type);
  }

  async function submitAssessment() {
    if (!formSubmitted) {
      setError("Confirm that you submitted the Google Form before saving your score.");
      return;
    }
    setSaving(true);
    setError("");
    try {
      if (assessment === "pretest") await api.completePretest();
      else await api.completePosttest();
      await onRefresh();
      setAssessment(null);
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  }

  const formUrl = assessment === "pretest" ? PRE_TEST_URL : POST_TEST_URL;

  return (
    <>
      <header className="topbar">
        <div className="brand">🛡️ Gym Infection Prevention</div>
        <button className="logout-button" onClick={onLogout}>Logout</button>
      </header>

      <main className="container">
        <section className="welcome hero-card">
          <div>
            <span className="research-badge">ACADEMIC RESEARCH PORTAL</span>
            <h1>Welcome, {student.name} 👋</h1>
          </div>
          <div className="participant-chip">Research Participant</div>
        </section>

        <section className="notice-card">
          <strong>Important:</strong> Complete the three research steps in order. The post-test unlocks as soon as all 12 intervention modules are complete.
        </section>

        <section className="section">
          <h2>Your Research Journey</h2>
          <div className="journey-grid">
            <div className={`journey-card ${student.pretest_completed ? "journey-done" : "journey-active"}`}>
              <div className="step">1</div>
              <span className="card-kicker">BASELINE ASSESSMENT</span>
              <h3>Pre-Test</h3>
              <p>{student.pretest_completed ? "Completed. Your pre-test has been recorded." : "Complete the research questionnaire before starting the educational intervention."}</p>
              <button className="primary-button" disabled={student.pretest_completed} onClick={() => openAssessment("pretest")}>
                {student.pretest_completed ? "✓ PRE-TEST COMPLETED" : "START PRE-TEST"}
              </button>
            </div>

            <div className={`journey-card ${student.pretest_completed ? "journey-active" : "journey-locked"}`}>
              <div className="step">2</div>
              <span className="card-kicker">STANDARDIZED INTERVENTION</span>
              <h3>Educational Intervention</h3>
              <p>{student.intervention_completed ? "All 12 intervention modules are complete." : student.pretest_completed ? "Your pre-test is complete. You can access the educational intervention." : "Complete the pre-test first."}</p>
              <button className="primary-button" disabled={!student.pretest_completed} onClick={onIntervention}>
                {student.intervention_completed ? "✓ REVIEW INTERVENTION" : student.pretest_completed ? "🔓 OPEN INTERVENTION" : "🔒 COMPLETE PRE-TEST FIRST"}
              </button>
              {student.pretest_completed && <small className="unlock-note">Unlocked permanently</small>}
            </div>

            <div className={`journey-card ${student.post_test_available ? "journey-active" : "journey-locked"}`}>
              <div className="step">3</div>
              <span className="card-kicker">FOLLOW-UP ASSESSMENT</span>
              <h3>Post-Test</h3>
              <p>{student.posttest_completed ? "Completed. Your post-test has been recorded." : student.post_test_available ? "Your follow-up assessment is now available." : "Locked until all intervention modules are completed."}</p>
              <button className="primary-button" disabled={!student.post_test_available || student.posttest_completed || !POST_TEST_URL} onClick={() => openAssessment("posttest")}>
                {student.posttest_completed ? "✓ POST-TEST COMPLETED" : !POST_TEST_URL ? "POST-TEST FORM NOT CONFIGURED" : student.post_test_available ? "🔓 START POST-TEST" : "🔒 LOCKED"}
              </button>
            </div>
          </div>
        </section>

        {student.post_test_available && !student.posttest_completed && POST_TEST_URL && <PostTestReminder onStart={() => openAssessment("posttest")} />}

        <section className="researcher-card">
          <h3>Research Information</h3>
          <p><strong>Researcher:</strong> Mr. Rohan More, M.Sc. Nursing Student</p>
          <p><strong>Department:</strong> Medical-Surgical Nursing</p>
          <p><strong>Institution:</strong> Symbiosis College of Nursing, Pune</p>
          <p><strong>Research Guide:</strong> Dr. Lija Prince, Associate Professor</p>
        </section>
      </main>

      {assessment && (
        <div className="assessment-overlay" role="dialog" aria-modal="true" aria-labelledby="assessment-title">
          <section className="assessment-modal">
            <button className="modal-close" onClick={() => setAssessment(null)} aria-label="Close">×</button>
            <span className="research-badge">{assessment === "pretest" ? "STEP 1 — BASELINE ASSESSMENT" : "STEP 3 — FOLLOW-UP ASSESSMENT"}</span>
            <h2 id="assessment-title">{assessment === "pretest" ? "Complete your Pre-Test" : "Complete your Post-Test"}</h2>
            <p>Complete and submit the questionnaire below, then confirm your submission. The research administrator will record the assessment score.</p>
            <div className="form-frame-wrap">
              {formUrl ? <iframe title={`${assessment} Google Form`} src={formUrl} loading="lazy" /> : <div className="form-missing">The questionnaire is unavailable right now. Please contact the research administrator.</div>}
            </div>
            <div className="score-entry">
              <label className="submission-confirmation">
                <input type="checkbox" checked={formSubmitted} onChange={(event) => setFormSubmitted(event.target.checked)} />
                I completed and submitted this Google Form.
              </label>
              <small>Scores are recorded by the research administrator and are not shown in participant accounts.</small>
            </div>
            {error && <div className="error">{error}</div>}
            <button className="primary-button full" onClick={submitAssessment} disabled={saving || !formUrl || !formSubmitted}>
              {saving ? "SAVING ASSESSMENT..." : "CONFIRM SUBMISSION & SAVE SCORE"}
            </button>
            <p className="verification-note">Portal note: this confirmation records the score entered here. Google Forms submission is not independently verified by this website.</p>
          </section>
        </div>
      )}

      <footer><strong>Gym Infection Prevention Research Portal</strong><br />Academic research participant platform</footer>
    </>
  );
}
