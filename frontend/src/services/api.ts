import axios, { type AxiosError } from "axios";

const api = axios.create({
  // Production is served from the same IIS origin as the API reverse proxy.
  // Development can override this with VITE_API_BASE_URL in frontend/.env.local.
  baseURL: import.meta.env.VITE_API_BASE_URL?.trim() || "/api/v1",
  headers: {
    "Content-Type": "application/json",
  },
});

// ==========================================================
// 1. REQUEST INTERCEPTOR
// ==========================================================

api.interceptors.request.use((config) => {
  const token = localStorage.getItem("ioft_access_token");

  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  } else {
    delete config.headers.Authorization;
  }

  return config;
});

// ==========================================================
// 2. RESPONSE INTERCEPTOR
// ==========================================================

let isRedirecting = false;

function getRequestPath(url?: string): string {
  if (!url) return "";

  // Axios config URLs may be relative or absolute.
  try {
    return new URL(url, api.defaults.baseURL).pathname;
  } catch {
    return url.split("?")[0];
  }
}

api.interceptors.response.use(
  (response) => response,
  (error: AxiosError) => {
    const statusCode = error.response?.status;
    const requestPath = getRequestPath(error.config?.url);

    const isLoginRequest = requestPath.endsWith("/auth/login");
    const isLogoutRequest = requestPath.endsWith("/auth/logout");

    if (statusCode === 401 && !isLoginRequest && !isLogoutRequest) {
      const token = localStorage.getItem("ioft_access_token");

      if (token) {
        localStorage.removeItem("ioft_access_token");
        localStorage.removeItem("ioft_user");
      }

      // Avoid redirect loops and allow the AuthContext to handle
      // local logout when the logout endpoint itself returns 401.
      if (
        token &&
        !isRedirecting &&
        window.location.pathname !== "/login"
      ) {
        isRedirecting = true;
        window.location.replace("/login");
      }
    }

    return Promise.reject(error);
  }
);

export default api;
