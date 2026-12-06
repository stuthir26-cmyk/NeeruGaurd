import type { Locale } from "../types";

const tag = (locale: Locale) => (locale === "kn" ? "kn-IN" : "en-IN");

export function formatNumber(value: number, locale: Locale = "en", digits = 1): string {
  return new Intl.NumberFormat(tag(locale), { maximumFractionDigits: digits }).format(value);
}

export function formatLitres(value: number, locale: Locale = "en"): string {
  return `${formatNumber(Math.round(value), locale, 0)} L`;
}

export function formatRupees(value: number, locale: Locale = "en", digits = 0): string {
  return `₹${formatNumber(value, locale, digits)}`;
}

export function formatPercent(ratio: number, locale: Locale = "en"): string {
  return `${formatNumber(ratio * 100, locale, 0)}%`;
}

export function formatDate(value: string, locale: Locale = "en"): string {
  const iso = value.length === 10 ? `${value}T00:00:00` : value;
  return new Intl.DateTimeFormat(tag(locale), {
    day: "numeric",
    month: "short",
    year: "numeric",
  }).format(new Date(iso));
}

export function formatDateTime(value: string, locale: Locale = "en"): string {
  return new Intl.DateTimeFormat(tag(locale), {
    day: "numeric",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date(value));
}

export function formatMonth(month: string, locale: Locale = "en", withYear = false): string {
  return new Intl.DateTimeFormat(tag(locale), withYear ? { month: "short", year: "numeric" } : { month: "short" })
    .format(new Date(`${month}-01T00:00:00`));
}

export function formatWeekday(value: string, locale: Locale = "en"): string {
  return new Intl.DateTimeFormat(tag(locale), { weekday: "short" }).format(new Date(`${value}T00:00:00`));
}
