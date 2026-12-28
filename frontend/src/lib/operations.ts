import { reportClientError } from "@/lib/error-reporting";

export const operationsBase = `${process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1"}/ops`;
export const operationsAuthExpiredEvent = "findpoint:operations-auth-expired";

export class OperationsError extends Error {
  status: number;
  details?: unknown;

  constructor(message: string, status: number, details?: unknown) {
    super(message);
    this.status = status;
    this.details = details;
  }
}

export async function opsRequest<T>(path: string, options: RequestInit = {}): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${operationsBase}${path}`, {
      credentials: "include",
      ...options,
      headers: {
        ...(options.body ? { "Content-Type": "application/json" } : {}),
        ...options.headers,
      },
    });
  } catch (error) {
    reportClientError("operations-request");
    throw error;
  }
  const body = await response.json().catch(() => {
    reportClientError("operations-request");
    return {};
  });
  if (!response.ok) {
    if (response.status === 401 && path !== "/me/" && path !== "/login/" && typeof window !== "undefined") {
      window.dispatchEvent(new Event(operationsAuthExpiredEvent));
    }
    if (response.status !== 401) reportClientError("operations-request");
    const message = typeof body.detail === "string"
      ? body.detail
      : Object.values(body.errors || {}).flat().join(" ") || "The operation could not be completed.";
    throw new OperationsError(message, response.status, body);
  }
  return body as T;
}

export function getCsrfCookie() {
  if (typeof document === "undefined") return "";
  const value = document.cookie.split("; ").find((row) => row.startsWith("csrftoken="));
  return value ? decodeURIComponent(value.split("=")[1]) : "";
}

export async function opsMutation<T>(path: string, method: "POST" | "PATCH" | "PUT" | "DELETE", body?: unknown) {
  return opsRequest<T>(path, {
    method,
    headers: { "X-CSRFToken": getCsrfCookie() },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
}

export async function opsUpload<T>(path: string, file: File) {
  const form = new FormData();
  form.append("image", file);
  const response = await fetch(`${operationsBase}${path}`, {
    method: "POST",
    credentials: "include",
    headers: { "X-CSRFToken": getCsrfCookie() },
    body: form,
  });
  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    const message =
      typeof body.detail === "string"
        ? body.detail
        : Object.values(body.errors || {}).flat().join(" ") || "The image could not be uploaded.";
    throw new OperationsError(message, response.status, body);
  }
  return body as T;
}

export type StaffUser = {
  username: string;
  email: string;
  name: string;
  is_superuser: boolean;
  is_staff?: boolean;
};
export type DashboardData = {
  counts: Record<string, number>;
  notifications: Array<{ id: string; type: string; title: string; message: string; url: string; created_at: string }>;
  generated_at: string;
};

export const statusTone: Record<string, string> = {
  new: "blue", requested: "amber", routed: "blue", in_progress: "purple", confirmed: "green",
  pending: "amber", approved: "green", rejected: "red", cancelled: "red", closed: "gray",
  completed: "green", delivered: "green", processing: "purple", dispatched: "blue",
  active: "green", inactive: "gray",
};

export function displayStatus(status: string) {
  return status.replaceAll("_", " ");
}

