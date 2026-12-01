/**
 * Unified Axios HTTP client with JWT Bearer auth, safe concurrent refresh queue, and error toast.
 */

import axios, { type AxiosRequestConfig, type InternalAxiosRequestConfig } from "axios";
import { ElMessage } from "element-plus";
import type { ApiResponse } from "@/types/api";

const BASE_URL = import.meta.env.VITE_API_BASE_URL || "/api/v1";

const ACCESS_TOKEN_KEY = "xc_access_token";
const REFRESH_TOKEN_KEY = "xc_refresh_token";

export const TOKEN_REFRESH_EVENT = "xc:token-refreshed";

export const tokenStorage = {
  getAccess: () => localStorage.getItem(ACCESS_TOKEN_KEY) || "",
  getRefresh: () => localStorage.getItem(REFRESH_TOKEN_KEY) || "",
  setTokens: (access: string, refresh?: string) => {
    localStorage.setItem(ACCESS_TOKEN_KEY, access);
    if (refresh) localStorage.setItem(REFRESH_TOKEN_KEY, refresh);
    window.dispatchEvent(new CustomEvent(TOKEN_REFRESH_EVENT, { detail: access }));
  },
  clear: () => {
    localStorage.removeItem(ACCESS_TOKEN_KEY);
    localStorage.removeItem(REFRESH_TOKEN_KEY);
    window.dispatchEvent(new CustomEvent(TOKEN_REFRESH_EVENT, { detail: "" }));
  },
};

const rawClient = axios.create({
  baseURL: BASE_URL,
  timeout: 20000,
});

rawClient.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  const token = tokenStorage.getAccess();
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

interface PendingEntry {
  resolve: (token: string) => void;
  reject: (err: unknown) => void;
}

let isRefreshing = false;
let pendingQueue: PendingEntry[] = [];

function flushPendingQueue(err: unknown, token?: string) {
  pendingQueue.forEach((entry) => {
    if (err || !token) {
      entry.reject(err);
    } else {
      entry.resolve(token);
    }
  });
  pendingQueue = [];
}

rawClient.interceptors.response.use(
  (response) => {
    if (response.config.responseType === "blob") {
      return response;
    }
    const payload = response.data as ApiResponse;
    if (payload && typeof payload.code === "number" && payload.code !== 0) {
      ElMessage.error(payload.message || "业务处理失败");
      return Promise.reject(new Error(payload.message || "业务处理失败"));
    }
    return response;
  },
  async (error) => {
    const status = error?.response?.status;
    const originalConfig = error?.config as InternalAxiosRequestConfig & { _retry?: boolean };

    if (
      status === 401 &&
      originalConfig &&
      !originalConfig._retry &&
      !originalConfig.url?.includes("/auth/login") &&
      !originalConfig.url?.includes("/auth/refresh") &&
      tokenStorage.getRefresh()
    ) {
      originalConfig._retry = true;
      if (isRefreshing) {
        return new Promise<string>((resolve, reject) => {
          pendingQueue.push({ resolve, reject });
        }).then((newToken) => {
          originalConfig.headers.Authorization = `Bearer ${newToken}`;
          return rawClient(originalConfig);
        });
      }

      isRefreshing = true;
      try {
        const res = await axios.post<ApiResponse<{ access_token: string }>>(
          `${BASE_URL}/auth/refresh`,
          {},
          { headers: { Authorization: `Bearer ${tokenStorage.getRefresh()}` } },
        );
        const newToken = res.data.data.access_token;
        tokenStorage.setTokens(newToken);
        flushPendingQueue(null, newToken);
        originalConfig.headers.Authorization = `Bearer ${newToken}`;
        return rawClient(originalConfig);
      } catch (refreshErr) {
        flushPendingQueue(refreshErr);
        tokenStorage.clear();
        window.location.href = "/login";
        return Promise.reject(refreshErr);
      } finally {
        isRefreshing = false;
      }
    }

    const body = error?.response?.data as ApiResponse | undefined;
    const msg = body?.message || error?.message || "网络请求异常";
    const trace = body?.trace_id ? ` [TraceID: ${body.trace_id.slice(0, 8)}]` : "";
    ElMessage.error(`${msg}${trace}`);

    if (status === 401 && !window.location.pathname.startsWith("/login")) {
      tokenStorage.clear();
      window.location.href = "/login";
    }
    return Promise.reject(error);
  },
);

export const http = {
  async get<T>(url: string, params?: Record<string, unknown>, config?: AxiosRequestConfig): Promise<T> {
    const res = await rawClient.get<ApiResponse<T>>(url, { params, ...config });
    return res.data.data;
  },
  async post<T>(url: string, data?: unknown, config?: AxiosRequestConfig): Promise<T> {
    const res = await rawClient.post<ApiResponse<T>>(url, data, config);
    return res.data.data;
  },
  async put<T>(url: string, data?: unknown, config?: AxiosRequestConfig): Promise<T> {
    const res = await rawClient.put<ApiResponse<T>>(url, data, config);
    return res.data.data;
  },
  async patch<T>(url: string, data?: unknown, config?: AxiosRequestConfig): Promise<T> {
    const res = await rawClient.patch<ApiResponse<T>>(url, data, config);
    return res.data.data;
  },
  async delete<T = null>(url: string, config?: AxiosRequestConfig): Promise<T> {
    const res = await rawClient.delete<ApiResponse<T>>(url, config);
    return res.data.data;
  },
  async download(url: string, filename: string, params?: Record<string, unknown>): Promise<void> {
    const res = await rawClient.get(url, { params, responseType: "blob" });
    const blob = new Blob([res.data]);
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = filename;
    link.click();
    URL.revokeObjectURL(link.href);
  },
};
