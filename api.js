(() => {
  class APIError extends Error {
    constructor(status, message) { super(message); this.status = status; }
  }
  let csrfToken = null;
  let user = null;
  let deviceId = localStorage.getItem("forever-crm-device-id");
  if (!deviceId) {
    deviceId = crypto.randomUUID ? crypto.randomUUID() : `${Date.now().toString(36)}-${Math.random().toString(36).slice(2)}`;
    localStorage.setItem("forever-crm-device-id", deviceId);
  }

  async function request(path, options = {}) {
    const config = { credentials: "same-origin", ...options };
    config.headers = { ...(options.headers || {}) };
    const isRawBody = config.body instanceof Blob || config.body instanceof ArrayBuffer || ArrayBuffer.isView(config.body);
    if (config.body && typeof config.body !== "string" && !(config.body instanceof FormData) && !isRawBody) {
      config.headers["Content-Type"] = "application/json";
      config.body = JSON.stringify(config.body);
    }
    if (options.method && options.method !== "GET" && csrfToken) config.headers["X-CSRF-Token"] = csrfToken;
    const response = await fetch(path, config);
    const contentType = response.headers.get("Content-Type") || "";
    const data = contentType.includes("application/json") ? await response.json() : await response.text();
    if (!response.ok) throw new APIError(response.status, data?.error || "Server bilan aloqa xatosi");
    return data;
  }
  function setSession(data) {
    if (data.user !== undefined) user = data.user;
    if ("csrfToken" in data) csrfToken = data.csrfToken;
  }
  async function loadConfig() { return request("/api/config"); }
  async function login(email, password) {
    const data = await request("/api/auth/login", { method: "POST", body: { email, password }, headers: { "X-Device-ID": deviceId } });
    setSession(data);
    return data;
  }
  async function me() { const data = await request("/api/auth/me"); setSession(data); return data; }
  async function verifyAdmin(email, password) { return request("/api/auth/verify-admin", { method: "POST", body: { email, password } }); }
  async function logout() {
    try { await request("/api/auth/logout", { method: "POST", body: {} }); }
    finally { user = null; csrfToken = null; }
  }
  async function bootstrap() { const data = await request("/api/bootstrap"); setSession(data); return data; }
  async function chat(message) { return request("/api/ai/chat", { method: "POST", body: { message } }); }
  async function exportCSV(query = "") {
    const response = await fetch(`/api/export.csv${query}`, { credentials: "same-origin" });
    if (!response.ok) {
      const data = await response.json();
      throw new APIError(response.status, data.error || "CSV eksport xatosi");
    }
    return response.blob();
  }

  window.ForeverAPI = {
    request, setSession, loadConfig, login, me, verifyAdmin, logout, bootstrap, chat, exportCSV,
    get user() { return user; },
    get deviceId() { return deviceId; },
    get leads() { return request("/api/leads"); },
    createLead: data => request("/api/leads", { method: "POST", body: data }),
    updateLead: (id, data) => request(`/api/leads/${id}`, { method: "PUT", body: data }),
    updateLeadHistory: (leadId, activityId, data) => request(`/api/leads/${leadId}/history/${activityId}`, { method: "PATCH", body: data }),
    deleteLead: id => request(`/api/leads/${id}`, { method: "DELETE" }),
    createOperator: data => request("/api/operators", { method: "POST", body: data }),
    updateOperator: (id, data) => request(`/api/operators/${id}`, { method: "PATCH", body: data }),
    updateSettings: data => request("/api/settings", { method: "PUT", body: data }),
    changePassword: data => request("/api/auth/change-password", { method: "POST", body: data }),
    report: (period, anchor) => request(`/api/reports?period=${encodeURIComponent(period)}${anchor ? `&anchor=${encodeURIComponent(anchor)}` : ""}`),
    exportReportCSV: (period, anchor) => exportCSV(`?period=${encodeURIComponent(period)}${anchor ? `&anchor=${encodeURIComponent(anchor)}` : ""}`),
    reminders: () => request("/api/reminders"),
    acknowledgeReminder: id => request(`/api/reminders/${id}/ack`, { method: "POST", body: {} }),
    students: (refresh = false) => request(`/api/students${refresh ? "?refresh=1" : ""}`)
  };
})();
