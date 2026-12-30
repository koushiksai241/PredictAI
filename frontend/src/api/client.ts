import axios, { AxiosError } from "axios";

const TOKEN_STORAGE_KEY = "predictai_access_token";

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_STORAGE_KEY);
}

export function setStoredToken(token: string | null): void {
  if (token) {
    localStorage.setItem(TOKEN_STORAGE_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_STORAGE_KEY);
  }
}

export const apiClient = axios.create({
  baseURL: "/api/v1",
  headers: {
    "Content-Type": "application/json",
  },
});

apiClient.interceptors.request.use((config) => {
  const token = getStoredToken();
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

apiClient.interceptors.response.use(
  (response) => response,
  (error: AxiosError) => {
    if (error.response?.status === 401 && getStoredToken()) {
      const requestUrl = error.config?.url ?? "";
      if (!requestUrl.includes("/auth/login")) {
        setStoredToken(null);
        window.dispatchEvent(new Event("predictai:unauthorized"));
      }
    }
    return Promise.reject(error);
  }
);

export function extractApiError(error: unknown, fallback = "An unexpected error occurred."): string {
  if (axios.isAxiosError(error)) {
    const data = error.response?.data as
      | {
          detail?: string | Array<{ msg?: string; loc?: Array<string | number> }>;
          details?: { errors?: Array<{ row_number: number; column?: string; message: string }> };
        }
      | undefined;

    if (typeof data?.detail === "string") {
      return data.detail;
    }
    if (Array.isArray(data?.detail) && data.detail.length > 0) {
      return data.detail
        .map((item) => {
          const field = item.loc ? item.loc[item.loc.length - 1] : "";
          return field ? `${field}: ${item.msg ?? "invalid"}` : (item.msg ?? "Validation error");
        })
        .join("; ");
    }
    if (error.message) {
      return error.message;
    }
  }
  if (error instanceof Error) {
    return error.message;
  }
  return fallback;
}
