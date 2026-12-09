import { createContext, useContext } from "react";
import type { ThemeDefinition, ThemeId } from "@/themes/themes";

export interface ThemeContextValue {
  theme: ThemeId;
  themeMeta: ThemeDefinition;
  themes: readonly ThemeDefinition[];
  setTheme: (nextTheme: ThemeId) => void;
}

export const ThemeContext = createContext<ThemeContextValue | null>(null);

export function useTheme(): ThemeContextValue {
  const ctx = useContext(ThemeContext);
  if (!ctx) {
    throw new Error("useTheme must be used within a ThemeProvider");
  }
  return ctx;
}
