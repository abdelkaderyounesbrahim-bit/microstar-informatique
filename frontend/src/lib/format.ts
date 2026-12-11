const backendUtcSuffix = /(?:Z|[+-]\d{2}:?\d{2})$/i;

/** Parse backend timestamps, which are stored as naive UTC or explicit ISO offsets. */
function parseBackendDate(value: string): Date {
  const normalized = backendUtcSuffix.test(value) ? value : `${value}Z`;
  return new Date(normalized);
}

export function dzd(value: string | number): string {
  return new Intl.NumberFormat("fr-DZ", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(Number(value || 0));
}

export function dateTime(value: string): string {
  return new Intl.DateTimeFormat("fr-DZ", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(parseBackendDate(value));
}

/** Convert a UTC timestamp to the browser's local datetime-local input value. */
export function dateInput(value: string | null): string {
  if (!value) return "";

  const date = parseBackendDate(value);
  if (Number.isNaN(date.getTime())) return "";

  const localDate = new Date(date.getTime() - date.getTimezoneOffset() * 60_000);
  return localDate.toISOString().slice(0, 16);
}

export function shortDate(value: string): string {
  return new Intl.DateTimeFormat("fr-DZ", { dateStyle: "medium" }).format(
    parseBackendDate(value),
  );
}
