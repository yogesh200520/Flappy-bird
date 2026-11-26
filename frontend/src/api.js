// Thin client for the Flask API. Requests go to /api (nginx or the Vite dev proxy forwards them).
const BASE = import.meta.env.VITE_API_BASE || "/api";

async function request(path, { method = "GET", body, token } = {}) {
  const headers = { "Content-Type": "application/json" };
  if (token) headers.Authorization = `Bearer ${token}`;
  let res;
  try {
    res = await fetch(`${BASE}${path}`, {
      method,
      headers,
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new Error("Cannot reach the server. Is the backend running?");
  }
  let data = {};
  try {
    data = await res.json();
  } catch {
    /* empty body */
  }
  if (!res.ok) {
    const err = new Error(data.error || `Request failed (${res.status})`);
    err.status = res.status;
    throw err;
  }
  return data;
}

export const api = {
  register: (username, email, password) =>
    request("/auth/register", { method: "POST", body: { username, email, password } }),
  login: (username, password) =>
    request("/auth/login", { method: "POST", body: { username, password } }),
  me: (token) => request("/auth/me", { token }),
  saveScore: (token, score) => request("/scores", { method: "POST", body: { score }, token }),
  myScores: (token) => request("/scores/me", { token }),
  leaderboard: (limit = 10) => request(`/leaderboard?limit=${limit}`),
  history: (token, limit = 10) => request(`/history?limit=${limit}`, { token }),
};
