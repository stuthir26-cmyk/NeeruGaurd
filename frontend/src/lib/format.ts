import type { Locale } from "../types";

export function formatNumber(value: number, locale: Locale = "en"): string {
  return new Intl.NumberFormat(locale === "kn" ? "kn-IN" : "en-IN", {
    maximumFractionDigits: 1,
  }).format(value);
}

export function formatLitres(value: number, locale: Locale = "en"): string {
  return `${formatNumber(value, locale)} L`;
}

export function formatDate(value: string, locale: Locale = "en"): string {
  return new Intl.DateTimeFormat(locale === "kn" ? "kn-IN" : "en-IN", {
    day: "numeric",
    month: "short",
    year: "numeric",
  }).format(new Date(`${value}T00:00:00`));
}
