const BASE = "";
const SERVER_DOWN = "Can't reach the ScanIT server. Start the backend (see README), then tap Retry.";

export class ApiError extends Error {
  constructor(status, detail) {
    const message =
      typeof detail === "string"
        ? detail
        : detail?.message || (Array.isArray(detail) ? detail.map((d) => d.msg).join("; ") : "Something went wrong");
    super(message);
    this.status = status;
    this.code = detail?.code;
    this.detail = detail;
  }
}

async function request(path, { method = "GET", json, form } = {}) {
  const opts = { method, headers: {} };
  if (json !== undefined) {
    opts.headers["Content-Type"] = "application/json";
    opts.body = JSON.stringify(json);
  } else if (form) {
    opts.body = form;
  }
  let res;
  try {
    res = await fetch(`${BASE}${path}`, opts);
  } catch {
    throw new ApiError(0, SERVER_DOWN);
  }
  if (res.status === 401) {
    window.location.replace("/auth/login");
    throw new ApiError(401, "Please sign in again.");
  }
  if (res.status === 204) return null;
  const body = await res.json().catch(() => null);
  // The Vite dev proxy answers 500/502/504 with a non-JSON body when the backend is down.
  if (body === null && !res.ok) throw new ApiError(res.status, `API error ${res.status}: ${path}`);
  if (!res.ok) throw new ApiError(res.status, body.detail ?? body);
  return body;
}


export const api = {
  enableAdminTest: (uid, password) => request(`/api/users/${uid}/admin-test`, { method: "POST", json: { password } }),
  referenceSummary: () => request("/api/reference/summary"),
  referenceSearch: (q) => request(`/api/reference/search?q=${encodeURIComponent(q)}&limit=50`),
  health: () => request("/health"),
  plans: () => request("/api/plans"),
  allergens: () => request("/api/allergens"),

  demoCheckout: (uid) => request(`/api/users/${uid}/checkout`, { method: "POST", json: { payment_method: "demo_card", confirmed: true } }),
  getUser: (uid) => request(`/api/users/${uid}`),
  setPlan: (uid, plan) => request(`/api/users/${uid}/plan`, { method: "POST", json: { plan } }),

  profiles: (uid) => request(`/api/users/${uid}/profiles`),
  createProfile: (uid, p) => request(`/api/users/${uid}/profiles`, { method: "POST", json: p }),
  updateProfile: (uid, id, p) => request(`/api/users/${uid}/profiles/${id}`, { method: "PUT", json: p }),
  deleteProfile: (uid, id) => request(`/api/users/${uid}/profiles/${id}`, { method: "DELETE" }),

  scanText: (uid, body) => request(`/api/users/${uid}/scans/text`, { method: "POST", json: body }),
  scanImage: (uid, { profileId, file, productName }) => {
    const form = new FormData();
    form.append("profile_id", profileId);
    if (productName) form.append("product_name", productName);
    form.append("image", file);
    return request(`/api/users/${uid}/scans/image`, { method: "POST", form });
  },
  correct: (uid, body) => request(`/api/users/${uid}/corrections`, { method: "POST", json: body }),
  history: (uid) => request(`/api/users/${uid}/scans`),
  deleteScan: (uid, id) => request(`/api/users/${uid}/scans/${id}`, { method: "DELETE" }),
};
