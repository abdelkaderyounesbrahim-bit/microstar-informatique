"use client";

import { useRef } from "react";
import { Icon } from "@/components/ui/icon";
import { useLocale } from "@/providers/locale-provider";
import type { Locale } from "@/types";

const options: { value: Locale; label: string; native: string }[] = [
  { value: "fr", label: "FR", native: "Français" },
  { value: "en", label: "EN", native: "English" },
  { value: "ar", label: "AR", native: "العربية" },
];

export function LanguagePicker({ compact = false }: { compact?: boolean }) {
  const { locale, setLocale, tKey } = useLocale();
  const detailsRef = useRef<HTMLDetailsElement>(null);

  return (
    <details className={`language-picker ${compact ? "language-picker-compact" : ""}`} ref={detailsRef}>
      <summary aria-label={tKey("layout.language_picker.choose_language")}>
        <Icon name="globe" size={16} />
        <span>{locale.toUpperCase()}</span>
        <Icon name="chevron" size={13} />
      </summary>
      <div className="language-picker-menu" role="group" aria-label={tKey("layout.language_picker.available_languages")}>
        {options.map((option) => (
          <button
            key={option.value}
            type="button"
            className={locale === option.value ? "active" : ""}
            aria-pressed={locale === option.value}
            onClick={() => {
              setLocale(option.value);
              if (detailsRef.current) detailsRef.current.open = false;
            }}
          >
            <span>{option.label}</span>
            <small>{option.native}</small>
            {locale === option.value && <Icon name="check" size={14} />}
          </button>
        ))}
      </div>
    </details>
  );
}
