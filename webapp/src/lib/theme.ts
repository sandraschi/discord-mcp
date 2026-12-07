export type ThemeId = "obsidian" | "carbon" | "synthwave" | "daylight";

export interface ThemeMeta {
  id: ThemeId;
  label: string;
}

export const THEMES: ThemeMeta[] = [
  { id: "obsidian", label: "Obsidian Indigo" },
  { id: "carbon", label: "Cockpit Carbon" },
  { id: "synthwave", label: "Synthwave" },
  { id: "daylight", label: "Daylight" },
];

const STORAGE_KEY = "discord-mcp-theme";

export function getStoredTheme(): ThemeId {
  try {
    const raw = localStorage.getItem(STORAGE_KEY) as ThemeId | null;
    if (raw && THEMES.some((t) => t.id === raw)) return raw;
  } catch {
    // ignore storage errors
  }
  return "obsidian";
}

export function applyTheme(id: ThemeId): void {
  const root = document.documentElement;
  root.dataset.theme = id;
  root.classList.toggle("dark", id !== "daylight");
  try {
    localStorage.setItem(STORAGE_KEY, id);
  } catch {
    // ignore storage errors
  }
}

export function nextTheme(current: ThemeId): ThemeId {
  const idx = THEMES.findIndex((t) => t.id === current);
  return THEMES[(idx + 1) % THEMES.length].id;
}
