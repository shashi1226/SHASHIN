"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";

import { useAuth } from "@/app/providers/auth-provider";
import ThemeToggle from "@/app/components/ThemeToggle";

const availableLinks = [
  { label: "Home", href: "/" },
  { label: "Analyze", href: "/analyze" },
];

const upcomingLinks = ["Learn", "Practice", "Progress"];

export default function Navbar() {
  const router = useRouter();
  const pathname = usePathname();
  const { status, user, logout, error } = useAuth();

  const [isLoggingOut, setIsLoggingOut] = useState(false);
  const [mobileMenuPath, setMobileMenuPath] = useState<string | null>(null);
  const mobileMenuToggleRef = useRef<HTMLButtonElement>(null);

  const isMobileMenuOpen = mobileMenuPath === pathname;

  // Closing before navigation deliberately does not move focus: the browser/Next.js
  // navigation should retain its normal route focus behavior.
  const closeMobileMenu = () => setMobileMenuPath(null);

  useEffect(() => {
    if (!isMobileMenuOpen) return;

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setMobileMenuPath(null);
        mobileMenuToggleRef.current?.focus();
      }
    };

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isMobileMenuOpen]);

  useEffect(() => {
    const handleHistoryNavigation = () => {
      // Do not force focus during browser Back/Forward navigation.
      setMobileMenuPath(null);
    };

    window.addEventListener("popstate", handleHistoryNavigation);
    return () => window.removeEventListener("popstate", handleHistoryNavigation);
  }, []);

  const isActiveRoute = (href: string) => {
    if (href === "/") return pathname === "/";
    return pathname === href || pathname.startsWith(`${href}/`);
  };

  const getLinkClassName = (href: string) => {
    const active = isActiveRoute(href);

    return [
      "rounded-control px-3.5 py-2.5 text-sm font-medium ui-transition active:scale-[0.98]",
      active
        ? "bg-surface-secondary text-foreground"
        : "text-muted-foreground hover:bg-surface-secondary hover:text-foreground active:bg-surface-secondary",
    ].join(" ");
  };

  const handleLogout = async () => {
    if (isLoggingOut) return;

    setIsLoggingOut(true);

    try {
      await logout();
      router.replace("/login");
    } catch {
      // AuthProvider preserves the user and exposes the logout error.
    } finally {
      setIsLoggingOut(false);
    }
  };

  const renderLogoutButton = (mobile = false) => (
    <button
      type="button"
      onClick={handleLogout}
      disabled={isLoggingOut}
      className={[
        "inline-flex min-h-10 items-center justify-center rounded-full border border-border-strong px-4 py-2 text-sm font-medium text-foreground ui-transition",
        "hover:bg-surface-secondary active:scale-[0.98] active:bg-surface-secondary disabled:cursor-not-allowed disabled:opacity-60",
        mobile ? "w-full" : "",
      ].join(" ")}
    >
      {isLoggingOut ? (
        <span className="flex items-center justify-center gap-2">
          <span
            aria-hidden="true"
            className="h-4 w-4 animate-spin rounded-full border-2 border-current border-t-transparent motion-reduce:animate-none"
          />
          Logging out...
        </span>
      ) : (
        "Logout"
      )}
    </button>
  );

  const renderLoginLink = (mobile = false) => (
    <Link
      href="/login"
      onClick={closeMobileMenu}
      className={[
        "inline-flex min-h-10 items-center justify-center rounded-full border border-border-strong px-4 py-2 text-sm font-medium text-foreground ui-transition",
        "hover:bg-surface-secondary active:scale-[0.98] active:bg-surface-secondary",
        mobile ? "w-full" : "",
      ].join(" ")}
    >
      Login
    </Link>
  );

  return (
    <header className="sticky top-0 z-40 border-b border-border bg-background/90 backdrop-blur-xl">
      <nav
        aria-label="Main navigation"
        className="mx-auto flex min-h-[76px] max-w-7xl items-center justify-between gap-4 px-4 py-3 sm:px-6 lg:px-8"
      >
        <Link
          href="/"
          onClick={closeMobileMenu}
          className="group flex min-w-0 shrink-0 items-center gap-3 rounded-control active:opacity-80"
          aria-label="SHASHIN home"
        >
          <span
            aria-hidden="true"
            className="relative flex h-10 w-10 shrink-0 items-center justify-center rounded-2xl border border-primary/30 bg-primary/10 text-primary"
          >
            <svg viewBox="0 0 32 32" fill="none" className="h-6 w-6">
              <circle
                cx="16"
                cy="16"
                r="10.5"
                stroke="currentColor"
                strokeWidth="1.6"
              />
              <circle
                cx="16"
                cy="16"
                r="4.2"
                stroke="currentColor"
                strokeWidth="1.6"
              />
              <path
                d="M16 2.8v4.1M16 25.1v4.1M2.8 16h4.1M25.1 16h4.1M6.65 6.65l2.9 2.9M22.45 22.45l2.9 2.9M25.35 6.65l-2.9 2.9M9.55 22.45l-2.9 2.9"
                stroke="currentColor"
                strokeWidth="1.4"
                strokeLinecap="round"
              />
            </svg>
          </span>

          <span className="min-w-0">
            <span className="block truncate text-lg font-semibold tracking-[0.16em] text-foreground">
              SHASHIN
            </span>
            <span className="hidden text-[10px] font-medium uppercase tracking-[0.18em] text-muted-foreground sm:block">
              See · Shoot · Improve
            </span>
          </span>
        </Link>

        <div className="hidden items-center gap-1 md:flex">
          {availableLinks.map((link) => (
            <Link
              key={link.href}
              href={link.href}
              className={getLinkClassName(link.href)}
              aria-current={isActiveRoute(link.href) ? "page" : undefined}
            >
              {link.label}
            </Link>
          ))}

          {upcomingLinks.map((label) => (
            <span
              key={label}
              aria-disabled="true"
              title={`${label} is coming soon`}
              className="cursor-not-allowed rounded-control px-3 py-2.5 text-sm font-medium text-muted"
            >
              {label}
              <span className="ml-1.5 text-[9px] font-semibold uppercase tracking-wide">
                Soon
              </span>
            </span>
          ))}
        </div>

        <div className="hidden shrink-0 items-center gap-3 md:flex">
          {status === "authenticated" && user && (
            <span
              className="max-w-36 truncate text-sm font-medium text-muted-foreground"
              title={user.display_name}
            >
              {user.display_name}
            </span>
          )}

          <ThemeToggle id="shashin-theme-desktop" />

          {status === "unauthenticated" && renderLoginLink()}
          {status === "authenticated" && renderLogoutButton()}
        </div>

        <div className="flex shrink-0 items-center gap-2 md:hidden">
          <ThemeToggle id="shashin-theme-mobile" />

          <button
            ref={mobileMenuToggleRef}
            type="button"
            onClick={() =>
              setMobileMenuPath(isMobileMenuOpen ? null : pathname)
            }
            aria-label={
              isMobileMenuOpen
                ? "Close navigation menu"
                : "Open navigation menu"
            }
            aria-expanded={isMobileMenuOpen}
            aria-controls="shashin-mobile-navigation"
            className="flex h-10 w-10 items-center justify-center rounded-xl border border-border-strong text-foreground ui-transition hover:bg-surface-secondary active:scale-[0.96] active:bg-surface-secondary"
          >
            {isMobileMenuOpen ? (
              <svg
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.8"
                strokeLinecap="round"
                className="h-5 w-5"
                aria-hidden="true"
              >
                <path d="M18 6 6 18M6 6l12 12" />
              </svg>
            ) : (
              <svg
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.8"
                strokeLinecap="round"
                className="h-5 w-5"
                aria-hidden="true"
              >
                <path d="M4 6h16M4 12h16M4 18h16" />
              </svg>
            )}
          </button>
        </div>
      </nav>

      <div
        id="shashin-mobile-navigation"
        hidden={!isMobileMenuOpen}
        className="border-t border-border bg-surface px-4 py-4 shadow-soft md:hidden sm:px-6"
      >
        <div className="mx-auto max-w-7xl space-y-4">
          <div className="grid gap-1">
            {availableLinks.map((link) => (
              <Link
                key={link.href}
                href={link.href}
                onClick={closeMobileMenu}
                className={getLinkClassName(link.href)}
                aria-current={isActiveRoute(link.href) ? "page" : undefined}
              >
                {link.label}
              </Link>
            ))}

            {upcomingLinks.map((label) => (
              <span
                key={label}
                aria-disabled="true"
                className="flex items-center justify-between rounded-control px-3.5 py-2.5 text-sm font-medium text-muted"
              >
                {label}
                <span className="text-[9px] font-semibold uppercase tracking-wide">
                  Coming soon
                </span>
              </span>
            ))}
          </div>

          <div className="space-y-3 border-t border-border pt-4">
            {status === "authenticated" && user && (
              <div className="rounded-card bg-surface-secondary px-4 py-3">
                <p className="text-xs text-muted-foreground">Signed in as</p>
                <p className="mt-1 truncate text-sm font-semibold text-foreground">
                  {user.display_name}
                </p>
              </div>
            )}

            {status === "unauthenticated" && renderLoginLink(true)}
            {status === "authenticated" && renderLogoutButton(true)}
          </div>
        </div>
      </div>

      {status === "authenticated" && error && (
        <div
          role="alert"
          className="mx-auto max-w-7xl px-4 pb-3 text-sm text-danger sm:px-6 lg:px-8"
        >
          {error}
        </div>
      )}
    </header>
  );
}
