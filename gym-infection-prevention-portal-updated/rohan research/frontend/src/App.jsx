import { useState } from "react";
import ConsentGate from "./components/ConsentGate";
import Login from "./components/Login";
import Signup from "./components/Signup";
import Dashboard from "./components/Dashboard";
import Intervention from "./components/Intervention";
import Admin from "./components/Admin";
import { api } from "./api";

export default function App() {
  const [screen, setScreen] = useState("consent");
  const [consentAccepted, setConsentAccepted] = useState(false);
  const [consentDetails, setConsentDetails] = useState(null);
  const [student, setStudent] = useState(null);

  async function loadStudent() {
    const token = localStorage.getItem("token");

    if (!token) {
      setScreen("login");
      return;
    }

    try {
      const data = await api.getMe();
      setStudent(data);
      setScreen("dashboard");
    } catch {
      localStorage.removeItem("token");
      setStudent(null);
      setScreen("login");
    }
  }

  async function handleConsentContinue(details) {
    setConsentDetails(details);
    setConsentAccepted(true);
    if (!localStorage.getItem("token")) {
      setScreen("login");
      return;
    }

    setScreen("loading");
    try {
      await api.acceptConsent(details);
      await loadStudent();
    } catch {
      localStorage.removeItem("token");
      setStudent(null);
      setScreen("login");
    }
  }

  function handleLogout() {
    localStorage.removeItem("token");
    setStudent(null);
    setConsentAccepted(false);
    setConsentDetails(null);
    setScreen("consent");
  }

  function returnToConsent() {
    setConsentAccepted(false);
    setConsentDetails(null);
    setScreen("consent");
  }

  async function refreshStudent() {
    const data = await api.getMe();
    setStudent(data);
    return data;
  }

  if (!consentAccepted) {
    return <ConsentGate onContinue={handleConsentContinue} />;
  }

  if (screen === "loading") {
    return (
      <div className="loading-page">
        <div className="spinner" />
        <h2>Loading research portal...</h2>
      </div>
    );
  }

  if (screen === "login") {
    return (
      <Login
        consentDetails={consentDetails}
        onLogin={async () => {
          await api.acceptConsent(consentDetails);
          await loadStudent();
        }}
        onSignup={() => setScreen("signup")}
        onAdminLogin={() => setScreen("admin-login")}
        onBackToConsent={returnToConsent}
      />
    );
  }

  if (screen === "admin-login") {
    return <Admin loginOnly onLogin={() => setScreen("admin")} onBack={() => setScreen("login")} />;
  }

  if (screen === "admin") {
    return <Admin onLogout={() => { localStorage.removeItem("adminToken"); setScreen("login"); }} />;
  }

  if (screen === "signup") {
    return (
      <Signup
        consentDetails={consentDetails}
        onSignupSuccess={() => setScreen("login")}
        onLogin={() => setScreen("login")}
        onBackToConsent={returnToConsent}
      />
    );
  }

  if (screen === "intervention") {
    return (
      <Intervention
        student={student}
        onComplete={async () => {
          await refreshStudent();
          setScreen("dashboard");
        }}
        onBack={() => setScreen("dashboard")}
      />
    );
  }

  return (
    <Dashboard
      student={student}
      onRefresh={refreshStudent}
      onIntervention={() => setScreen("intervention")}
      onLogout={handleLogout}
    />
  );
}
