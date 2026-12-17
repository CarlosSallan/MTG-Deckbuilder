import { en, es, type TextKey } from "./texts";

export type Language = "en" | "es";
export type Currency = "usd" | "eur";

// The first time we use the language of the browser
function getFirstLanguage(): Language {
  if (navigator.language.startsWith("es")) {
    return "es";
  }
  return "en";
}

function readLanguage(): Language {
  const saved = localStorage.getItem("deckforge.language");
  if (saved === "en" || saved === "es") {
    return saved;
  }
  return getFirstLanguage();
}

function readCurrency(): Currency {
  const saved = localStorage.getItem("deckforge.currency");
  if (saved === "usd" || saved === "eur") {
    return saved;
  }
  if (getFirstLanguage() === "es") {
    return "eur";
  }
  return "usd";
}

// They are outside React so any function can use them. App draws everything again when they change.
let language = readLanguage();
let currency = readCurrency();
document.documentElement.lang = language;

export function getLanguage() {
  return language;
}

export function setLanguage(newLanguage: Language) {
  language = newLanguage;
  localStorage.setItem("deckforge.language", newLanguage);
  document.documentElement.lang = newLanguage;
}

export function getCurrency() {
  return currency;
}

export function setCurrency(newCurrency: Currency) {
  currency = newCurrency;
  localStorage.setItem("deckforge.currency", newCurrency);
}

// Text in the language of the user. t("added", { name: "Sol Ring" }) fills the {name} of the text
export function t(key: TextKey, values: Record<string, string | number> = {}) {
  let text = en[key];
  if (language === "es") {
    text = es[key];
  }
  for (const [name, value] of Object.entries(values)) {
    text = text.replaceAll(`{${name}}`, String(value));
  }
  return text;
}

function getLocale() {
  if (language === "es") {
    return "es-ES";
  }
  return "en-US";
}

export function formatNumber(value: number) {
  return value.toLocaleString(getLocale());
}

// withSign adds the + of the positive ones
function getSignDisplay(withSign: boolean) {
  if (withSign) {
    return "exceptZero";
  }
  return "auto";
}

export function formatPercent(value: number, withSign = false, decimals = 0) {
  return value.toLocaleString(getLocale(), {
    style: "percent", signDisplay: getSignDisplay(withSign), maximumFractionDigits: decimals,
  });
}

export function formatDate(date: string) {
  return new Date(date).toLocaleDateString(getLocale(), { day: "numeric", month: "long", year: "numeric" });
}

// For the days of the API, that are in UTC
export function formatDay(date: string) {
  return new Date(date).toLocaleDateString(getLocale(), { day: "numeric", month: "short", timeZone: "UTC" });
}

export function formatDateTime(date: string) {
  return new Date(date).toLocaleString(getLocale(), { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
}

export function formatMoney(value: number | null, withSign = false) {
  if (value == null) {
    return "—";
  }
  return value.toLocaleString(getLocale(), { style: "currency", currency, signDisplay: getSignDisplay(withSign) });
}
