import { useEffect, useState } from "react";
import { api } from "../api";

export default function Admin({ loginOnly = false, onLogin, onLogout, onBack }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [rows, setRows] = useState([]);
  const [drafts, setDrafts] = useState({});
  const [savingKey, setSavingKey] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function loadRows() {
    setLoading(true);
    setError("");
    try {
      const result = await api.getAdminAssessments();
      setRows(result.assessments);
      setDrafts(Object.fromEntries(result.assessments.flatMap((row) => [
        [`${row.id}-pretest`, row.pretest_score ?? ""],
        [`${row.id}-posttest`, row.posttest_score ?? ""],
      ])));
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function saveScore(row, assessment) {
    const key = `${row.id}-${assessment}`;
    const value = drafts[key];
    if (value === "" || !Number.isFinite(Number(value)) || Number(value) < 0) {
      setError("Enter a valid score of zero or higher.");
      return;
    }
    setSavingKey(key);
    setError("");
    try {
      await api.saveAdminScore(row.id, assessment, value);
      await loadRows();
    } catch (err) {
      setError(err.message);
    } finally {
      setSavingKey("");
    }
  }

  function scoreCell(row, assessment) {
    const key = `${row.id}-${assessment}`;
    const completedAt = row[`${assessment}_completed_at`];
    return (
      <div className="admin-score-editor">
        <input aria-label={`${assessment} score for ${row.name}`} type="number" min="0" step="0.01" value={drafts[key] ?? ""} onChange={(event) => setDrafts((current) => ({ ...current, [key]: event.target.value }))} placeholder={completedAt ? "Enter score" : "Not completed"} disabled={!completedAt} />
        <button className="score-save-button" disabled={!completedAt || savingKey === key || String(drafts[key] ?? "") === String(row[`${assessment}_score`] ?? "")} onClick={() => saveScore(row, assessment)}>{savingKey === key ? "Saving…" : "Save"}</button>
      </div>
    );
  }

  useEffect(() => {
    if (!loginOnly) loadRows();
  }, [loginOnly]);

  async function handleLogin(event) {
    event.preventDefault();
    setError("");
    try {
      const result = await api.adminLogin({ email, password });
      localStorage.setItem("adminToken", result.access_token);
      onLogin();
    } catch (err) {
      setError(err.message);
    }
  }

  if (loginOnly) {
    return (
      <div className="auth-page">
        <section className="auth-visual"><div className="visual-content"><div className="badge">RESEARCH ADMINISTRATION</div><h1>Assessment<br />Records</h1><p>Authorized access to participant scores.</p></div></section>
        <section className="auth-container"><div className="auth-card">
          <div className="shield">🔐</div><h2>Admin Login</h2><p className="muted">Sign in with the administrator credentials configured on the server.</p>
          {error && <div className="error">{error}</div>}
          <form onSubmit={handleLogin}>
            <label htmlFor="admin-email">Admin email</label><input id="admin-email" type="email" required value={email} onChange={(event) => setEmail(event.target.value)} autoComplete="username" />
            <label htmlFor="admin-password">Admin password</label><input id="admin-password" type="password" required value={password} onChange={(event) => setPassword(event.target.value)} autoComplete="current-password" />
            <button className="primary-button full">ADMIN LOGIN</button>
          </form>
          <div className="switch-auth"><button className="link-button" onClick={onBack}>Back to participant login</button></div>
        </div></section>
      </div>
    );
  }

  return (
    <>
      <header className="topbar"><div className="brand">🛡️ Gym Infection Prevention · Admin</div><button className="logout-button" onClick={onLogout}>Logout</button></header>
      <main className="container">
        <section className="welcome hero-card"><div><span className="research-badge">RESTRICTED ADMIN VIEW</span><h1>Assessment Scores</h1><p>Scores are shown with participant names from the research database.</p></div><button className="logout-button" onClick={loadRows} disabled={loading}>Refresh</button></section>
        {error && <div className="error">{error}</div>}
        <section className="admin-table-card">
          {loading ? <p>Loading assessment records…</p> : rows.length === 0 ? <p>No participant records are available yet.</p> : (
            <div className="table-scroll"><table className="admin-table"><thead><tr><th>Name</th><th>Email</th><th>Pre-test score</th><th>Pre-test date</th><th>Post-test score</th><th>Post-test date</th></tr></thead>
              <tbody>{rows.map((row) => <tr key={row.id}><td>{row.name}</td><td>{row.email}</td><td>{scoreCell(row, "pretest")}</td><td>{row.pretest_completed_at ? new Date(row.pretest_completed_at + "Z").toLocaleString() : "—"}</td><td>{scoreCell(row, "posttest")}</td><td>{row.posttest_completed_at ? new Date(row.posttest_completed_at + "Z").toLocaleString() : "—"}</td></tr>)}</tbody>
            </table></div>
          )}
        </section>
      </main>
    </>
  );
}
