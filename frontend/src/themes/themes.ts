export type ThemeId = "navy" | "emerald" | "orange" | "crimson";

export interface ThemeDefinition {
  id: ThemeId;
  shortLabel: string;
  name: string;
  description: string;
  dotColor: string;
  preview: {
    background: string;
    card: string;
    primary: string;
    secondaryAccent: string;
  };
}

export const THEME_STORAGE_KEY = "marketops-theme";
export const DEFAULT_THEME_ID: ThemeId = "navy";

export const THEMES: readonly ThemeDefinition[] = [
  {
    id: "navy",
    shortLabel: "Navy",
    name: "Navy",
    description: "Institutional electric blue",
    dotColor: "#2FA8FF",
    preview: {
      background: "#050D24",
      card: "#0B1730",
      primary: "#2FA8FF",
      secondaryAccent: "#1E6BFF",
    },
  },
  {
    id: "emerald",
    shortLabel: "Green",
    name: "Green",
    description: "Emerald quantitative dark",
    dotColor: "#22E88A",
    preview: {
      background: "#04140F",
      card: "#082219",
      primary: "#22E88A",
      secondaryAccent: "#0F8F63",
    },
  },
  {
    id: "orange",
    shortLabel: "Orange",
    name: "Orange",
    description: "Dark amber trading desk",
    dotColor: "#FF9A1F",
    preview: {
      background: "#140A04",
      card: "#221208",
      primary: "#FF9A1F",
      secondaryAccent: "#C96A12",
    },
  },
  {
    id: "crimson",
    shortLabel: "Red",
    name: "Red",
    description: "Dark crimson terminal",
    dotColor: "#FF2D4A",
    preview: {
      background: "#14050A",
      card: "#230911",
      primary: "#FF2D4A",
      secondaryAccent: "#B01230",
    },
  },
] as const;

export function isValidThemeId(value: string | null | undefined): value is ThemeId {
  return value === "navy" || value === "emerald" || value === "orange" || value === "crimson";
}
