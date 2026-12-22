"use client";

export type ClientErrorSource =
  | "window-error"
  | "unhandled-rejection"
  | "react-boundary"
  | "operations-request"
  | "enquiry-submit"
  | "account-signin"
  | "catalogue-load"
  | "tracking-request"
  | "preorder-request";

let reportsSent = 0;

export function reportClientError(source: ClientErrorSource) {
  if (reportsSent >= 20) return;
  reportsSent += 1;
  void fetch("/api/client-errors", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ source }),
    keepalive: true,
  }).then((response) => {
    if (!response.ok) console.warn("Client error report could not be recorded.");
  }).catch(() => console.warn("Client error report could not be recorded."));
}
