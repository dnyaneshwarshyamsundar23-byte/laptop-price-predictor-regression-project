import { useState } from "react";
import { api } from "../api";

export default function Login({
  onLogin,
  onSignup,
  onAdminLogin,
  onBackToConsent,
  consentDetails,
}) {
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const email = consentDetails?.email || "";

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    setLoading(true);

    try {
      const data = await api.login(email);
      localStorage.setItem("token", data.access_token);
      try {
        await onLogin();
      } catch (loginError) {
        localStorage.removeItem("token");
        throw loginError;
      }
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
          <div className="badge">ACADEMIC RESEARCH</div>
          <h1>
            Gym Infection
            <br />
            Prevention
          </h1>
          <p>Learn • Practise • Protect</p>
        </div>
      </section>

      <section className="auth-container">
        <div className="auth-card">
          <div className="shield">🛡️</div>
          <h2>Participant Login</h2>
          <p className="muted">
            Sign in using the email address you entered on the consent form. No code or password is required.
          </p>

          {error && <div className="error">{error}</div>}

          <form onSubmit={handleSubmit}>
            <label htmlFor="email">Email</label>
            <input
              id="email"
              type="email"
              required
              autoComplete="email"
              value={email}
              readOnly
            />

            <button className="primary-button full" disabled={loading || !email}>
              {loading ? "Logging in..." : "LOGIN"}
            </button>
          </form>

          <div className="switch-auth">
            New participant?{" "}
            <button className="link-button" onClick={onSignup}>
              Create Account
            </button>
          </div>
          <div className="switch-auth">
            Administrator?{" "}
            <button className="link-button" onClick={onAdminLogin}>Admin login</button>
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
