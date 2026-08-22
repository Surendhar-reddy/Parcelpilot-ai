// All ParcelPilot data, policy documents, and LLM calls live on the backend.
// This module is a thin client: it never holds business data itself, and
// it never sends an account_id the server should trust for authorization --
// the server resolves account scope from the session token alone.

const API_BASE = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

let authToken = null;

export function setToken(token) {
  authToken = token;
}

function authHeaders() {
  return authToken ? { Authorization: `Bearer ${authToken}` } : {};
}

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...authHeaders(),
      ...(options.headers || {}),
    },
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = body.detail || detail;
    } catch {
      /* ignore */
    }
    const err = new Error(detail);
    err.status = res.status;
    throw err;
  }
  return res.json();
}

export function listDemoUsers() {
  return request("/api/auth/demo-users");
}

export async function login(userId) {
  const data = await request("/api/auth/login", {
    method: "POST",
    body: JSON.stringify({ user_id: userId }),
  });
  setToken(data.token);
  return data;
}

export function sendChat(messages) {
  return request("/api/chat", {
    method: "POST",
    body: JSON.stringify({ messages }),
  });
}

export function getMyOrders() {
  return request("/api/orders");
}

export function getMyTickets() {
  return request("/api/tickets");
}

export function confirmAction({ ticket_id, severity, reason, confirmation_token, confirmed }) {
  return request("/api/actions/confirm", {
    method: "POST",
    body: JSON.stringify({ ticket_id, severity, reason, confirmation_token, confirmed }),
  });
}
