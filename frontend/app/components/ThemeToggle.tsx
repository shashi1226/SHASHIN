"use client";

import { useTheme, type ThemePreference } from "@/app/providers/theme-provider";

interface ThemeToggleProps {
  /** Unique ID supplied by each Navbar instance (desktop/mobile). */
  id: string;
}

export default function ThemeToggle({ id }: ThemeToggleProps) {
  const { theme, ready, setTheme } = useTheme();

  const handleChange = (
    event: React.ChangeEvent<HTMLSelectElement>,
  ) => {
    setTheme(event.target.value as ThemePreference);
  };

  return (
    <div className="flex items-center gap-2 rounded-full border border-border bg-surface px-3 py-2 text-foreground shadow-sm">
      <svg
        viewBox="0 0 20 20"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.5"
        className="h-4 w-4 shrink-0 text-muted-foreground"
        aria-hidden="true"
      >
        <circle cx="10" cy="10" r="3.25" />
        <path
          d="M10 1.75v2M10 16.25v2M18.25 10h-2M3.75 10h-2m14.08-5.83-1.42 1.42M5.59 14.41l-1.42 1.42m11.66 0-1.42-1.42M5.59 5.59 4.17 4.17"
          strokeLinecap="round"
        />
      </svg>

      <label htmlFor={id} className="sr-only">
        Appearance theme
      </label>

      <select
        id={id}
        value={theme}
        onChange={handleChange}
        disabled={!ready}
        className="min-h-6 cursor-pointer bg-transparent text-xs font-medium text-foreground outline-none disabled:cursor-wait disabled:opacity-60"
      >
        <option value="system">System</option>
        <option value="light">Light</option>
        <option value="dark">Dark</option>
      </select>
    </div>
  );
}
