"use client";

import { useEffect } from "react";
import { reportClientError } from "@/lib/error-reporting";

export default function GlobalError({ reset }: { error: Error & { digest?: string }; reset: () => void }) {
  useEffect(() => reportClientError("react-boundary"), []);
  return <html lang="en"><body><main><h1>Something went wrong.</h1><p>Please try again.</p><button onClick={reset}>Try again</button></main></body></html>;
}
