/**
 * Two languages: English (the source texts) and Russian.
 * The chosen language is kept in localStorage; switching reloads the page,
 * so every text on every screen is rendered in the same language.
 */
import { RU, RU_PATTERNS } from './i18n.ru';

export type Lang = 'en' | 'ru';

const KEY = 'uni-portal.lang';

function readLang(): Lang {
  try {
    return localStorage.getItem(KEY) === 'ru' ? 'ru' : 'en';
  } catch {
    return 'en';
  }
}

export const lang: Lang = readLang();

export function setLang(next: Lang): void {
  try {
    localStorage.setItem(KEY, next);
  } catch {
    /* storage unavailable */
  }
  location.reload();
}

/** Translates a text; `{name}` placeholders are filled from `params`. */
export function t(text: string, params: Record<string, string | number> = {}): string {
  const found = lang === 'ru' ? (RU[text] ?? text) : text;
  return found.replace(/\{(\w+)\}/g, (all, name) => String(params[name] ?? all));
}

/** Translates a message that came from the server (some contain numbers or codes). */
export function tMessage(message: string): string {
  if (lang !== 'ru') return message;
  if (RU[message]) return RU[message];
  for (const [pattern, replacement] of RU_PATTERNS) {
    if (pattern.test(message)) return message.replace(pattern, replacement);
  }
  return message;
}
