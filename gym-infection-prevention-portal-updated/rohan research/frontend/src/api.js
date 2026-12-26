const API_URL =
  import.meta.env.VITE_API_URL || "http://127.0.0.1:8000/api";

function formatErrorDetail(detail) {
  if (typeof detail === "string" && detail.trim()) {
    return detail;
  }

  if (Array.isArray(detail)) {
    const messages = detail
      .map((item) => {
        if (typeof item === "string") {
          return item;
        }
        if (!item || typeof item !== "object") {
          return "";
        }

        const message =
          [item.msg, item.message, item.detail].find(
            (value) => typeof value === "string" && value.trim()
          ) || "";
        const location = Array.isArray(item.loc)
          ? item.loc.filter((part) => part !== "body").join(".")
          : "";

        return message ? `${location ? `${location}: ` : ""}${message}` : "";
      })
      .filter(Boolean);

    if (messages.length) {
      return messages.join("; ");
    }
  }

  if (detail && typeof detail === "object") {
    const message = [detail.message, detail.msg, detail.detail].find(
      (value) => typeof value === "string" && value.trim()
    );
    if (message) {
      return message;
    }
  }

  return "Something went wrong. Please check your information and try again.";
}

async function request(endpoint, options = {}) {
  const token = localStorage.getItem("token");

  const headers = {
    "Content-Type": "application/json",
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...(options.headers || {}),
  };

  let response;

  try {
    response = await fetch(`${API_URL}${endpoint}`, {
      ...options,
      headers,
    });
  } catch {
    throw new Error(
      "Cannot connect to the research server. Please make sure FastAPI is running on port 8000."
    );
  }

  const data = await response.json().catch(() => ({}));

  if (!response.ok) {
    throw new Error(formatErrorDetail(data.detail));
  }

  return data;
}

export const api = {
  signup(data) {
    return request("/auth/signup", {
      method: "POST",
      body: JSON.stringify(data),
    });
  },

  login(email) {
    return request("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email }),
    });
  },

  acceptConsent(data) {
    return request("/research/consent", {
      method: "POST",
      body: JSON.stringify(data),
    });
  },

  adminLogin(data) {
    return request("/auth/admin-login", {
      method: "POST",
      body: JSON.stringify(data),
    });
  },

  getAdminAssessments() {
    return request("/admin/assessments", {
      headers: { Authorization: `Bearer ${localStorage.getItem("adminToken") || ""}` },
    });
  },

  getMe() {
    return request("/me");
  },

  getAssessmentQuestions(assessment) {
    return request(`/research/assessments/${assessment}/questions`);
  },

  submitAssessment(assessment, answers) {
    return request(`/research/assessments/${assessment}/submit`, {
      method: "POST",
      body: JSON.stringify(answers),
    });
  },

  completeModule(moduleNumber) {
    return request(`/research/module/${moduleNumber}`, {
      method: "POST",
    });
  },

  saveAdminScore(studentId, assessment, section, score) {
    return request(`/admin/assessments/${studentId}/${assessment}/${section}`, {
      method: "PATCH",
      headers: { Authorization: `Bearer ${localStorage.getItem("adminToken") || ""}` },
      body: JSON.stringify({ score: Number(score) }),
    });
  },

  deleteParticipant(studentId, emailConfirmation) {
    return request(`/admin/participants/${studentId}`, {
      method: "DELETE",
      body: JSON.stringify({ email_confirmation: emailConfirmation }),
      headers: { Authorization: `Bearer ${localStorage.getItem("adminToken") || ""}` },
    });
  },
};
