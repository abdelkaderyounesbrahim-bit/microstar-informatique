import arabicMessages from "./locales/ar.json";
import englishMessages from "./locales/en.json";
import frenchMessages from "./locales/fr.json";
import type { Locale } from "@/types";

/**
 * Central translation catalogs for the storefront and administration UI.
 * Namespaced semantic IDs are used for new and migrated features. The
 * phrase-based `translate` helper remains as a compatibility layer while
 * older screens are migrated without disrupting their existing translations.
 */
type TranslationValue = string | { [key: string]: TranslationValue };
type TranslationCatalog = { [key: string]: TranslationValue };

const catalogs: Record<Locale, TranslationCatalog> = {
  ar: arabicMessages,
  en: englishMessages,
  fr: frenchMessages,
};

/** Read both legacy flat keys and nested namespaces from the JSON catalogs. */
function getMessage(catalog: TranslationCatalog, key: string): string | undefined {
  const direct = catalog[key];
  if (typeof direct === "string") return direct;

  let current: TranslationValue | undefined = catalog;
  for (const part of key.split(".")) {
    if (!current || typeof current === "string") return undefined;
    current = current[part];
  }
  return typeof current === "string" ? current : undefined;
}

export const DEFAULT_LOCALE: Locale = "en";

export function translate(
  locale: Locale,
  arabic: string,
  french: string,
  english?: string,
): string {
  if (locale === "ar") return getMessage(catalogs.ar, arabic) || arabic;
  if (locale === "fr") return getMessage(catalogs.fr, `${arabic}|${french}`) || french || arabic;

  // English is the store's source locale. Never silently show French on an
  // English page; use the English catalog, then explicit English, then source.
  return getMessage(catalogs.en, arabic) || english || arabic;
}

/** Translate a stable, namespaced message ID (for example campaigns.list.title).
 * English is the source locale and the fallback for missing translations.
 */
export function translateKey(locale: Locale, key: string): string {
  if (locale === "ar") return getMessage(catalogs.ar, key) || getMessage(catalogs.en, key) || key;
  if (locale === "fr") return getMessage(catalogs.fr, key) || getMessage(catalogs.en, key) || key;
  return getMessage(catalogs.en, key) || key;
}
