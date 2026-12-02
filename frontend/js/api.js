// API client: in-memory access token, automatic refresh through the httpOnly cookie, SSE streaming.
const BASE = "/api/v1";
let accessToken = null;
let onSignedOut = () => {};

export const setSignedOutHandler = (fn) => (onSignedOut = fn);
export const hasToken = () => !!accessToken;

export class ApiError extends Error {
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}

function describeError(data, status) {
  const detail = data && data.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail.length) {
    const first = detail[0];
    const field = (first.loc || []).slice(1).join(" ");
    return `${field ? field + ": " : ""}${first.msg || "Invalid value"}`.replace("Value error, ", "");
  }
  return status === 429 ? "Too many attempts. Please wait a moment." : "Something went wrong. Please try again.";
}

export async function refreshSession() {
  try {
    const response = await fetch(`${BASE}/auth/refresh`, { method: "POST" });
    if (!response.ok) return false;
    accessToken = (await response.json()).access_token;
    return true;
  } catch {
    return false;
  }
}

async function raw(path, { method = "GET", body, auth = true } = {}) {
  const headers = {};
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (auth && accessToken) headers.Authorization = `Bearer ${accessToken}`;
  return fetch(BASE + path, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) });
}

export async function request(path, options = {}) {
  let response = await raw(path, options);
  if (response.status === 401 && options.auth !== false && !path.startsWith("/auth/")) {
    if (await refreshSession()) response = await raw(path, options);
    else {
      accessToken = null;
      onSignedOut();
      throw new ApiError(401, "Please sign in again.");
    }
  }
  if (response.status === 204) return null;
  let data = null;
  try {
    data = await response.json();
  } catch {
    /* empty body */
  }
  if (!response.ok) throw new ApiError(response.status, describeError(data, response.status));
  return data;
}

const get = (p) => request(p);
const send = (method) => (p, body) => request(p, { method, body });
const post = send("POST"), put = send("PUT"), patch = send("PATCH"), del = send("DELETE");

export const api = {
  async register(payload) {
    const data = await request("/auth/register", { method: "POST", body: payload, auth: false });
    accessToken = data.access_token;
  },
  async login(payload) {
    const data = await request("/auth/login", { method: "POST", body: payload, auth: false });
    accessToken = data.access_token;
  },
  async logout() {
    try { await post("/auth/logout"); } finally { accessToken = null; }
  },
  me: () => get("/auth/me"),
  status: () => request("/system/status", { auth: false }),
  updateProfile: (b) => patch("/me", b),
  changePassword: async (b) => { const d = await put("/me/password", b); accessToken = d.access_token; },
  notificationPrefs: () => get("/me/notification-preferences"),
  saveNotificationPrefs: (b) => put("/me/notification-preferences", b),
  exportData: () => get("/me/export"),
  deleteAccount: async () => { await del("/me"); accessToken = null; },
  dashboard: () => get("/insights/dashboard"),
  prediction: () => get("/predictions/cycle"),
  cycles: () => get("/cycles"),
  addCycle: (b) => post("/cycles", b),
  updateCycle: (id, b) => patch(`/cycles/${id}`, b),
  deleteCycle: (id) => del(`/cycles/${id}`),
  calendar: (month) => get(`/calendar?month=${month}`),
  dailyLog: (date) => get(`/daily-logs/${date}`),
  saveDailyLog: (date, b) => put(`/daily-logs/${date}`, b),
  deleteDailyLog: (date) => del(`/daily-logs/${date}`),
  moods: (start, end) => get(`/moods?start=${start}&end=${end}`),
  saveMood: (date, b) => put(`/moods/${date}`, b),
  clearMood: (date) => del(`/moods/${date}`),
  moodInsights: (days) => get(`/moods/insights?days=${days}`),
  conversations: () => get("/conversations"),
  createConversation: () => post("/conversations", {}),
  conversation: (id) => get(`/conversations/${id}`),
  renameConversation: (id, title) => patch(`/conversations/${id}`, { title }),
  deleteConversation: (id) => del(`/conversations/${id}`),
};

/** Parses a buffer of SSE text; returns [events, remainder]. Pure, so it is unit-testable. */
export function parseSSE(buffer) {
  const events = [];
  const blocks = buffer.split("\n\n");
  const remainder = blocks.pop();
  for (const block of blocks) {
    let event = "message";
    const data = [];
    for (const line of block.split("\n")) {
      if (line.startsWith("event:")) event = line.slice(6).trim();
      else if (line.startsWith("data:")) data.push(line.slice(5).trim());
    }
    if (data.length) {
      try { events.push({ event, data: JSON.parse(data.join("\n")) }); } catch { /* ignore */ }
    }
  }
  return [events, remainder];
}

/** Sends a chat message and calls handlers.{meta,sources,delta,safety,error,done} as events arrive. */
export async function streamMessage(conversationId, content, handlers, signal) {
  const send_ = () =>
    fetch(`${BASE}/conversations/${conversationId}/messages`, {
      method: "POST",
      signal,
      headers: { "Content-Type": "application/json", Authorization: `Bearer ${accessToken}` },
      body: JSON.stringify({ content }),
    });
  let response = await send_();
  if (response.status === 401 && (await refreshSession())) response = await send_();
  if (!response.ok) {
    let data = null;
    try { data = await response.json(); } catch { /* ignore */ }
    throw new ApiError(response.status, describeError(data, response.status));
  }
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, "\n");
    const [events, rest] = parseSSE(buffer);
    buffer = rest;
    for (const { event, data } of events) handlers[event]?.(data);
  }
}
