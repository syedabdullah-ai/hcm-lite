import axios from "axios";

export const demoMode = import.meta.env.VITE_PUBLIC_DEMO === "true";
const backend = (import.meta.env.VITE_API_URL || "").replace(/\/+$/, "");
const demoBackendReady = !demoMode || /^https:\/\/[^/]+$/.test(backend);

const api = axios.create({
  baseURL: backend || (import.meta.env.DEV ? "http://localhost:8000" : "/"),
  headers: { "Content-Type": "application/json" },
  timeout: 30000,
});

api.interceptors.request.use((config) => {
  if (!demoBackendReady) throw new Error("Hosted demo backend is not configured.");
  const token = localStorage.getItem("token");
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

api.interceptors.response.use(
  (res) => res,
  (error) => {
    const data = error.response?.data;
    if (Array.isArray(data?.detail)) {
      data.detail = data.detail.map(item => item.msg).join(", ");
    }
    if (error.response?.status === 401) {
      localStorage.removeItem("token");
      localStorage.removeItem("role");
      localStorage.removeItem("email");
      localStorage.removeItem("must_change_password");
      if (window.location.pathname !== "/login") window.location.href = "/login";
    }
    if (error.response?.status === 403 && data?.detail === "Complete face enrollment first" && window.location.pathname !== "/employee/enroll") {
      window.location.href = "/employee/enroll";
    }
    return Promise.reject(error);
  }
);

export default api;