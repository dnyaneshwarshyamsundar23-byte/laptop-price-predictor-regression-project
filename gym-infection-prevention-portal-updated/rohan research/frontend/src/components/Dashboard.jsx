import { useEffect, useState } from "react";
import PostTestReminder from "./PostTestReminder";
import { api } from "../api";

export default function Dashboard({ student, onRefresh, onIntervention, onLogout }) {
  const [assessment, setAssessment] = useState(null);
  const [questions, setQuestions] = useState(null);
  const [answers, setAnswers] = useState({
    section_b: {},
    section_c: {},
    demographics: {},
  });
  const [loadingQuestions, setLoadingQuestions] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!assessment) return undefined;

    let active = true;
    setQuestions(null);
    setAnswers({ section_b: {}, section_c: {}, demographics: {} });
    setError("");
    setLoadingQuestions(true);

    api.getAssessmentQuestions(assessment)
      .then((result) => {
        if (active) setQuestions(result);
      })
      .catch((err) => {
        if (active) setError(err.message);
      })
      .finally(() => {
        if (active) setLoadingQuestions(false);
      });

    return () => {
      active = false;
    };
  }, [assessment]);

  function openAssessment(type) {
    setAssessment(type);
  }

  function selectAnswer(section, questionId, value) {
    setAnswers((current) => ({
      ...current,
      [section]: { ...current[section], [questionId]: value },
    }));
  }

  function updateDemographic(field, value) {
    setAnswers((current) => {
      const demographics = {
        information_sources: [],
        information_source_other: "",
        ...current.demographics,
        [field]: value,
      };
      if (field === "received_prevention_information" && value === "No") {
        demographics.information_sources = [];
        demographics.information_source_other = "";
      }
      if (field === "information_sources" && !value.includes("Others")) {
        demographics.information_source_other = "";
      }
      return { ...current, demographics };
    });
  }

  function toggleInformationSource(source) {
    const sources = answers.demographics.information_sources || [];
    updateDemographic(
      "information_sources",
      sources.includes(source)
        ? sources.filter((item) => item !== source)
        : [...sources, source]
    );
  }

  const demographics = answers.demographics;
  const demographicsComplete = Boolean(
    demographics.age_range &&
    demographics.gender &&
    demographics.college_name?.trim() &&
    demographics.education_level &&
    demographics.gym_attendance_duration &&
    demographics.gym_attendance_frequency &&
    demographics.workout_session_duration &&
    demographics.received_prevention_information &&
    (
      demographics.received_prevention_information === "No" ||
      (
        demographics.information_sources?.length &&
        (
          !demographics.information_sources.includes("Others") ||
          demographics.information_source_other?.trim()
        )
      )
    )
  );

  const allQuestionsAnswered = Boolean(
    questions &&
    (assessment !== "pretest" || demographicsComplete) &&
    questions.section_b.questions.every((question) => answers.section_b[question.id]) &&
    questions.section_c.questions.every((question) => answers.section_c[question.id])
  );

  async function submitAssessment(event) {
    event.preventDefault();
    if (!assessment || !allQuestionsAnswered) return;

    setSaving(true);
    setError("");
    try {
      await api.submitAssessment(assessment, {
        section_b_answers: answers.section_b,
        section_c_answers: answers.section_c,
        ...(assessment === "pretest" ? { demographics: answers.demographics } : {}),
      });
      await onRefresh();
      setAssessment(null);
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  }

  function renderDemographics() {
    const section = questions?.section_a;
    if (!section) return null;

    return (
      <section className="assessment-section">
        <h3>{section.title}</h3>
        <p>{section.instructions}</p>
        {section.questions.map((question) => {
          if (question.show_when) {
            const currentValue = demographics[question.show_when.field];
            const visible = question.show_when.equals
              ? currentValue === question.show_when.equals
              : Array.isArray(currentValue) &&
                currentValue.includes(question.show_when.includes);
            if (!visible) return null;
          }

          if (question.type === "text") {
            return (
              <label className="demographic-text-field" key={question.id}>
                <span>{question.prompt}</span>
                <input
                  type="text"
                  required={question.id === "college_name" || question.id === "information_source_other"}
                  value={demographics[question.id] || ""}
                  onChange={(event) => updateDemographic(question.id, event.target.value)}
                  maxLength="200"
                />
              </label>
            );
          }

          return (
            <fieldset className="assessment-question" key={question.id}>
              <legend>{question.prompt}</legend>
              <div className="assessment-options">
                {question.options.map((option) => (
                  <label className="assessment-option" key={option}>
                    <input
                      type={question.type === "multiple_choice" ? "checkbox" : "radio"}
                      name={`demographic-${question.id}`}
                      value={option}
                      checked={
                        question.type === "multiple_choice"
                          ? (demographics[question.id] || []).includes(option)
                          : demographics[question.id] === option
                      }
                      onChange={() => {
                        if (question.type === "multiple_choice") {
                          toggleInformationSource(option);
                        } else {
                          updateDemographic(question.id, option);
                        }
                      }}
                    />
                    <span>{option}</span>
                  </label>
                ))}
              </div>
            </fieldset>
          );
        })}
      </section>
    );
  }

  function renderQuestions(sectionKey) {
    const section = questions?.[sectionKey];
    if (!section) return null;

    return (
      <section className="assessment-section">
        <h3>{section.title}</h3>
        <p>{section.instructions}</p>
        {section.questions.map((question, index) => (
          <fieldset className="assessment-question" key={`${sectionKey}-${question.id}`}>
            <legend>{index + 1}. {question.prompt}</legend>
            <div className="assessment-options">
              {question.options.map((option) => (
                <label className="assessment-option" key={option.value}>
                  <input
                    type="radio"
                    name={`${sectionKey}-${question.id}`}
                    value={option.value}
                    checked={answers[sectionKey][question.id] === option.value}
                    onChange={() => selectAnswer(sectionKey, question.id, option.value)}
                  />
                  <span>{option.label}</span>
                </label>
              ))}
            </div>
          </fieldset>
        ))}
      </section>
    );
  }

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
              <button className="primary-button" disabled={!student.post_test_available || student.posttest_completed} onClick={() => openAssessment("posttest")}>
                {student.posttest_completed ? "✓ POST-TEST COMPLETED" : student.post_test_available ? "🔓 START POST-TEST" : "🔒 LOCKED"}
              </button>
            </div>
          </div>
        </section>

        {student.post_test_available && !student.posttest_completed && (
          <PostTestReminder onStart={() => openAssessment("posttest")} />
        )}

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
          <section className="assessment-modal assessment-native-modal">
            <button className="modal-close" onClick={() => setAssessment(null)} aria-label="Close">×</button>
            <span className="research-badge">{assessment === "pretest" ? "STEP 1 — BASELINE ASSESSMENT" : "STEP 3 — FOLLOW-UP ASSESSMENT"}</span>
            <h2 id="assessment-title">{assessment === "pretest" ? "Complete your Pre-Test" : "Complete your Post-Test"}</h2>
            <p>Your answers are submitted securely and linked to your participant record. Scores are not shown in the participant portal.</p>

            {loadingQuestions && <p role="status">Loading questionnaire…</p>}
            {error && <div className="error" role="alert">{error}</div>}
            {questions && (
              <form onSubmit={submitAssessment}>
                {assessment === "pretest" && renderDemographics()}
                {renderQuestions("section_b")}
                {renderQuestions("section_c")}
                <div className="assessment-submit">
                  <p>Answer every required question. Section C records practice responses; your scores remain hidden from participant pages.</p>
                  <button className="primary-button full" type="submit" disabled={saving || !allQuestionsAnswered}>
                    {saving ? "SUBMITTING..." : "SUBMIT ASSESSMENT"}
                  </button>
                </div>
              </form>
            )}
          </section>
        </div>
      )}

      <footer><strong>Gym Infection Prevention Research Portal</strong><br />Academic research participant platform</footer>
    </>
  );
}
