/**
 * Per-building access codes (X-Building-Token, PRD F9). A code is shown once when a
 * building is created, so the browser remembers it. The synthetic seed building has a
 * published demo code, so the demo works without typing anything.
 */
const STORAGE_KEY = "neeruguard.tokens";

export const DEMO_TOKENS: Record<string, string> = {
  "kengeri-hostel-a": "neeruguard-demo-kengeri-hostel-a",
};

function readAll(storage: Pick<Storage, "getItem"> | undefined): Record<string, string> {
  try {
    const raw = storage?.getItem(STORAGE_KEY);
    const parsed = raw ? JSON.parse(raw) : {};
    return parsed && typeof parsed === "object" ? parsed : {};
  } catch {
    return {};
  }
}

function browserStorage(): Storage | undefined {
  return typeof window === "undefined" ? undefined : window.localStorage;
}

export function getToken(buildingId: string, storage: Pick<Storage, "getItem"> | undefined = browserStorage()): string | null {
  return readAll(storage)[buildingId] ?? DEMO_TOKENS[buildingId] ?? null;
}

export function setToken(
  buildingId: string,
  token: string,
  storage: Pick<Storage, "getItem" | "setItem"> | undefined = browserStorage(),
): void {
  const all = readAll(storage);
  const trimmed = token.trim();
  if (trimmed) all[buildingId] = trimmed;
  else delete all[buildingId];
  storage?.setItem(STORAGE_KEY, JSON.stringify(all));
}
