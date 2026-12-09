import { useCallback, useEffect, useMemo, useState, type ReactNode } from "react";
import { ThemeContext, type ThemeContextValue } from "@/themes/context";
import {
  DEFAULT_THEME_ID,
  isValidThemeId,
  THEME_STORAGE_KEY,
  THEMES,
  type ThemeId,
} from "@/themes/themes";

function readStoredTheme(): ThemeId {
  try {
    const stored = window.localStorage.getItem(THEME_STORAGE_KEY);
    if (isValidThemeId(stored)) {
      return stored;
    }
  } catch {
    // Ignore storage errors in restricted browser contexts
  }
  return DEFAULT_THEME_ID;
}

function applyThemeToDom(themeId: ThemeId) {
  document.documentElement.setAttribute("data-theme", themeId);
}

export function ThemeProvider({
  children,
  initialTheme,
}: {
  children: ReactNode;
  initialTheme?: ThemeId;
}) {
  const [theme, setThemeState] = useState<ThemeId>(() => initialTheme ?? readStoredTheme());

  useEffect(() => {
    applyThemeToDom(theme);
    try {
      window.localStorage.setItem(THEME_STORAGE_KEY, theme);
    } catch {
      // Ignore storage errors
    }
  }, [theme]);

  const setTheme = useCallback((nextTheme: ThemeId) => {
    applyThemeToDom(nextTheme);
    setThemeState(nextTheme);
  }, []);

  const value = useMemo<ThemeContextValue>(() => {
    const themeMeta = THEMES.find((t) => t.id === theme) ?? THEMES[0];
    return {
      theme,
      themeMeta,
      themes: THEMES,
      setTheme,
    };
  }, [theme, setTheme]);

  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>;
}
