
"use client";

import {
  createContext,
  useCallback,
  useContext,
  useSyncExternalStore,
  type ReactNode,
} from "react";

export type ThemePreference = "system" | "light" | "dark";
export type ResolvedTheme = "light" | "dark";

interface ThemeContextValue {
  theme: ThemePreference;
  resolvedTheme: ResolvedTheme;
  ready: boolean;
  setTheme: (theme: ThemePreference) => void;
}

interface ThemeProviderProps {
  children: ReactNode;
}

const STORAGE_KEY = "shashin-theme";

const ThemeContext = createContext<ThemeContextValue | undefined>(
  undefined,
);

const listeners = new Set<() => void>();

function isThemePreference(value: unknown): value is ThemePreference {
  return value === "system" || value === "light" || value === "dark";
}

function getStoredPreference(): ThemePreference {
  try {
    const stored = localStorage.getItem(STORAGE_KEY);

    return isThemePreference(stored) ? stored : "system";
  } catch {
    return "system";
  }
}

function getSystemTheme(): ResolvedTheme {
  return window.matchMedia("(prefers-color-scheme: dark)").matches
    ? "dark"
    : "light";
}

function resolveTheme(preference: ThemePreference): ResolvedTheme {
  return preference === "system" ? getSystemTheme() : preference;
}

function applyTheme(theme: ResolvedTheme): void {
  const root = document.documentElement;

  root.classList.toggle("dark", theme === "dark");
  root.style.colorScheme = theme;
}

function notifyListeners(): void {
  listeners.forEach((listener) => listener());
}

function getThemeSnapshot(): ThemePreference {
  return getStoredPreference();
}

function getResolvedThemeSnapshot(): ResolvedTheme {
  return resolveTheme(getStoredPreference());
}

function getServerThemeSnapshot(): ThemePreference {
  return "system";
}

function getServerResolvedThemeSnapshot(): ResolvedTheme {
  return "light";
}

function subscribe(callback: () => void): () => void {
  const mediaQuery = window.matchMedia(
    "(prefers-color-scheme: dark)",
  );

  const handleSystemChange = () => {
    if (getStoredPreference() === "system") {
      applyTheme(getSystemTheme());
      notifyListeners();
    }
  };

  const handleStorageChange = (event: StorageEvent) => {
    if (event.key !== STORAGE_KEY && event.key !== null) {
      return;
    }

    applyTheme(resolveTheme(getStoredPreference()));
    notifyListeners();
  };

  listeners.add(callback);

  mediaQuery.addEventListener("change", handleSystemChange);
  window.addEventListener("storage", handleStorageChange);

  // Synchronise the document with the current preference.
  applyTheme(getResolvedThemeSnapshot());

  return () => {
    listeners.delete(callback);

    mediaQuery.removeEventListener("change", handleSystemChange);
    window.removeEventListener("storage", handleStorageChange);
  };
}

export function ThemeProvider({ children }: ThemeProviderProps) {
  const theme = useSyncExternalStore(
    subscribe,
    getThemeSnapshot,
    getServerThemeSnapshot,
  );

  const resolvedTheme = useSyncExternalStore(
    subscribe,
    getResolvedThemeSnapshot,
    getServerResolvedThemeSnapshot,
  );

  const setTheme = useCallback((nextTheme: ThemePreference) => {
    try {
      localStorage.setItem(STORAGE_KEY, nextTheme);
    } catch {
      // Continue with the current-session theme if storage is unavailable.
    }

    applyTheme(resolveTheme(nextTheme));
    notifyListeners();
  }, []);

  const value: ThemeContextValue = {
    theme,
    resolvedTheme,
    ready: true,
    setTheme,
  };

  return (
    <ThemeContext.Provider value={value}>
      {children}
    </ThemeContext.Provider>
  );
}

export function useTheme(): ThemeContextValue {
  const context = useContext(ThemeContext);

  if (context === undefined) {
    throw new Error("useTheme must be used within a ThemeProvider.");
  }

  return context;
}
