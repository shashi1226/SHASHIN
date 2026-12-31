import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import "./globals.css";

import { AuthProvider } from "@/app/providers/auth-provider";
import { ThemeProvider } from "@/app/providers/theme-provider";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: {
    default: "SHASHIN — AI Photography Coach",
    template: "%s | SHASHIN",
  },
  description:
    "Learn photography, understand your shots, and improve with SHASHIN — your AI-powered photography coach.",
};

/*
 * Apply the saved theme before the page is displayed.
 * This uses the same storage key and rules as ThemeProvider.
 */
const themeInitializationScript = `
(function () {
  var preference = "system";

  try {
    var storedPreference = localStorage.getItem("shashin-theme");

    if (
      storedPreference === "system" ||
      storedPreference === "light" ||
      storedPreference === "dark"
    ) {
      preference = storedPreference;
    }
  } catch (error) {
    // Fall back to the system preference.
  }

  var resolvedTheme = preference;

  if (preference === "system") {
    resolvedTheme = window.matchMedia(
      "(prefers-color-scheme: dark)"
    ).matches ? "dark" : "light";
  }

  var root = document.documentElement;

  root.classList.toggle("dark", resolvedTheme === "dark");
  root.style.colorScheme = resolvedTheme;
})();
`;

export default function RootLayout({
  children,
}: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      suppressHydrationWarning
      className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}
    >
      <head>
        <script
          dangerouslySetInnerHTML={{
            __html: themeInitializationScript,
          }}
        />
      </head>

      <body className="min-h-full flex flex-col">
        <a className="skip-link" href="#page-content">
          Skip to main content
        </a>
        <ThemeProvider>
          <AuthProvider>{children}</AuthProvider>
        </ThemeProvider>
      </body>
    </html>
  );
}
