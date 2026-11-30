"use client";

import { createContext, useContext, useEffect, useState } from "react";
import type { Locale } from "@/lib/content";

type LocaleContextValue = { locale: Locale; toggle: () => void; setLocale: (locale: Locale) => void };
const LocaleContext = createContext<LocaleContextValue | null>(null);

export function LocaleProvider({ children }: { children: React.ReactNode }) {
  const [locale, setLocaleState] = useState<Locale>("en");
  useEffect(() => {
    const stored = localStorage.getItem("findpoint-locale") as Locale | null;
    if (stored) setLocaleState(stored);
  }, []);
  useEffect(() => {
    document.documentElement.lang = locale;
    document.documentElement.dir = locale === "ar" ? "rtl" : "ltr";
    localStorage.setItem("findpoint-locale", locale);
  }, [locale]);
  const setLocale = (value: Locale) => setLocaleState(value);
  return (
    <LocaleContext.Provider value={{ locale, setLocale, toggle: () => setLocaleState((current) => current === "en" ? "ar" : "en") }}>
      {children}
    </LocaleContext.Provider>
  );
}

export function useLocale() {
  const value = useContext(LocaleContext);
  if (!value) throw new Error("useLocale must be used within LocaleProvider");
  return value;
}
