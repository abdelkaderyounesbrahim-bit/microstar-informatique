"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import type { Locale } from "@/types";
import { DEFAULT_LOCALE, translate, translateKey } from "@/i18n";

type Translate = (arabic: string, french: string, english?: string) => string;
type TranslateKey = (key: string) => string;
type LocaleContextValue = {
  locale: Locale;
  setLocale: (locale: Locale) => void;
  t: Translate;
  tKey: TranslateKey;
};

const LocaleContext = createContext<LocaleContextValue | null>(null);
const STORAGE_KEY = "microstar-locale";

export function LocaleProvider({ children }: { children: React.ReactNode }) {
  const [locale, setLocaleState] = useState<Locale>(DEFAULT_LOCALE);

  useEffect(() => {
    try {
      const saved = localStorage.getItem(STORAGE_KEY);
      if (saved === "fr" || saved === "ar" || saved === "en") {
        setLocaleState(saved);
      }
    } catch {
      // Keep the English default when browser storage is unavailable.
    }
  }, []);

  useEffect(() => {
    document.documentElement.lang = locale;
    document.documentElement.dir = locale === "ar" ? "rtl" : "ltr";
    document.body.dataset.locale = locale;
  }, [locale]);

  const setLocale = useCallback((value: Locale) => {
    setLocaleState(value);
    try {
      localStorage.setItem(STORAGE_KEY, value);
    } catch {
      // Language switching still works for the current session.
    }
  }, []);

  const t = useCallback<Translate>(
    (arabic, french, english) => translate(locale, arabic, french, english),
    [locale],
  );

  const tKey = useCallback<TranslateKey>(
    (key) => translateKey(locale, key),
    [locale],
  );

  const value = useMemo(
    () => ({ locale, setLocale, t, tKey }),
    [locale, setLocale, t, tKey],
  );

  return <LocaleContext.Provider value={value}>{children}</LocaleContext.Provider>;
}

export function useLocale() {
  const context = useContext(LocaleContext);
  if (!context) throw new Error("useLocale must be used inside LocaleProvider");
  return context;
}
