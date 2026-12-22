const API_BASE = import.meta.env.VITE_API_BASE || "";

export function getToken() {
  return localStorage.getItem("skillpath_token");
}

export function setToken(token) {
  if (token) {
    localStorage.setItem("skillpath_token", token);
  } else {
    localStorage.removeItem("skillpath_token");
  }
}

async function request(path, options = {}) {
  const token = getToken();
  const isFormData = typeof FormData !== "undefined" && options.body instanceof FormData;
  const headers = {
    ...(isFormData ? {} : { "Content-Type": "application/json" }),
    ...(options.headers || {}),
  };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  let res;
  try {
    res = await fetch(`${API_BASE}${path}`, {
      ...options,
      headers,
    });
  } catch {
    throw new Error(
      "Backend server unreachable. Please ensure FastAPI is running on http://127.0.0.1:8000."
    );
  }

  const rawText = await res.text().catch(() => "");
  let data = {};
  if (rawText) {
    try {
      data = JSON.parse(rawText);
    } catch {
      data = {};
    }
  }

  if (!res.ok) {
    if ((res.status === 500 || res.status === 502 || res.status === 503 || res.status === 504) && !data.detail) {
      const err = new Error(
        "Backend server unreachable. Please ensure FastAPI is running on http://127.0.0.1:8000."
      );
      err.status = res.status;
      throw err;
    }
    const err = new Error(data.detail || `Request failed (${res.status})`);
    err.status = res.status;
    throw err;
  }
  return data;
}

export const api = {
  register: (body) => request("/api/auth/register", { method: "POST", body: JSON.stringify(body) }),
  login: (body) => request("/api/auth/login", { method: "POST", body: JSON.stringify(body) }),
  sendVerification: (email) =>
    request("/api/auth/send-verification", { method: "POST", body: JSON.stringify({ email }) }),
  verifyEmail: (email, code) =>
    request("/api/auth/verify-email", { method: "POST", body: JSON.stringify({ email, code }) }),
  forgotPassword: (email) =>
    request("/api/auth/forgot-password", { method: "POST", body: JSON.stringify({ email }) }),
  resetPassword: (email, code, new_password) =>
    request("/api/auth/reset-password", { method: "POST", body: JSON.stringify({ email, code, new_password }) }),
  demoLogin: () => request("/api/auth/demo", { method: "POST" }),

  getProfile: () => request("/api/profile"),
  updateProfile: (body) => request("/api/profile", { method: "PUT", body: JSON.stringify(body) }),
  getSkillsCatalog: () => request("/api/skills"),
  saveSkills: (skills) => request("/api/profile/skills", { method: "POST", body: JSON.stringify({ skills }) }),
  parseResume: (file) => {
    const fd = new FormData();
    fd.append("file", file);
    return request("/api/skills/parse-resume", { method: "POST", body: fd });
  },
  resetResumeSeededSkills: () => request("/api/skills/resume-seed", { method: "DELETE" }),
  resetUnverifiedSkills: () => request("/api/skills/reset-unverified", { method: "DELETE" }),

  startAssessment: (skill_id, difficulty = "Mixed") =>
    request("/api/assessment/start", { method: "POST", body: JSON.stringify({ skill_id, difficulty }) }),
  submitAssessment: (payload) =>
    request("/api/assessment/submit", { method: "POST", body: JSON.stringify(payload) }),
  getAssessmentHistory: () => request("/api/assessment/history"),
  getAssessmentAnalytics: (skill_id) => request(`/api/assessment/analytics?skill_id=${skill_id}`),

  getJobs: () => request("/api/jobs"),
  evaluateCareer: (target_job_id) =>
    request("/api/career/evaluate", { method: "POST", body: JSON.stringify({ target_job_id }) }),
  getEligibleCareers: () => request("/api/career/eligible"),
  getCareerHistory: () => request("/api/career/history"),
  getSkillGaps: (jobId) => request(`/api/skills/gaps${jobId ? `?job_id=${jobId}` : ""}`),

  generateRoadmap: (target_job_id) =>
    request("/api/roadmap/generate", { method: "POST", body: JSON.stringify({ target_job_id }) }),
  getRoadmap: () => request("/api/roadmap"),
  updateRoadmapProgress: (item_id, status) =>
    request("/api/roadmap/progress", { method: "PATCH", body: JSON.stringify({ item_id, status }) }),
  updateRoadmapStageStatus: (stage_id, status) =>
    request(`/api/roadmap/stages/${stage_id}/status`, { method: "PATCH", body: JSON.stringify({ status }) }),

  extractJD: (description) =>
    request("/api/ml/extract-jd", { method: "POST", body: JSON.stringify({ description }) }),
  getSampleJDs: () => request("/api/ml/job-descriptions"),
  getMLEvaluation: () => request("/api/ml/evaluation"),
};
