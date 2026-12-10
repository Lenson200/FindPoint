"use client";

import { useEffect } from "react";
import { reportClientError } from "@/lib/error-reporting";
import { useLocale } from "@/components/LocaleProvider";

export default function ErrorPage({ reset }: { error: Error & { digest?: string }; reset: () => void }) {
  const { locale } = useLocale();
  const en = locale === "en";
  useEffect(() => reportClientError("react-boundary"), []);
  return <main className="container section"><h1>{en?"Something went wrong.":"حدث خطأ ما."}</h1><p>{en?"Please try again.":"يرجى المحاولة مرة أخرى."}</p><button className="button" onClick={reset}>{en?"Try again":"حاول مرة أخرى"}</button></main>;
}
