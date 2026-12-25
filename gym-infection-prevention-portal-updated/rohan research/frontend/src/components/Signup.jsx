import { useState } from "react";
import { api } from "../api";

export default function Signup({
  onSignupSuccess,
  onLogin,
  onBackToConsent,
  consentDetails,
}) {
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    setSuccess("");
    setLoading(true);

    try {
      await api.signup(consentDetails);
      setSuccess("Account created successfully. Please log in.");
      setTimeout(onSignupSuccess, 900);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="auth-page">
      <section className="auth-visual">
        <div className="visual-content">
          <div className="badge">RESEARCH PARTICIPANT</div>
          <h1>
            Create Your
            <br />
            Account
          </h1>
          <p>Your research journey starts here.</p>
        </div>
      </section>

      <section className="auth-container">
        <div className="auth-card">
          <div className="shield">🛡️</div>
          <h2>Participant Registration</h2>
          <p className="muted">
            Create an account with the participant details and consent you just provided.
          </p>

          {error && <div className="error">{error}</div>}
          {success && <div className="success">{success}</div>}

          <form onSubmit={handleSubmit}>
            <label htmlFor="name">Participant name</label>
            <input id="name" value={consentDetails.name} readOnly />

            <label htmlFor="signup-email">Email</label>
            <input
              id="signup-email"
              type="email"
              autoComplete="email"
              value={consentDetails.email}
              readOnly
            />

            <button className="primary-button full" disabled={loading}>
              {loading ? "Creating..." : "CREATE ACCOUNT"}
            </button>
          </form>

          <div className="switch-auth">
            Already registered?{" "}
            <button className="link-button" onClick={onLogin}>
              Login
            </button>
          </div>
          <div className="switch-auth">
            <button className="link-button" onClick={onBackToConsent}>
              Review or change consent details
            </button>
          </div>
        </div>
      </section>
    </div>
  );
}
