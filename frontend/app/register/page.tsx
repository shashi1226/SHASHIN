
"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";

import Navbar from "../components/Navbar";
import { useAuth } from "../providers/auth-provider";

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export default function RegisterPage() {
  const router = useRouter();
  const { register, isAuthenticated, isLoading, error } = useAuth();

  const [displayName, setDisplayName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");

  const [validationError, setValidationError] = useState<string | null>(null);
  const [apiError, setApiError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  // Prevent duplicate requests even if the submit handler fires rapidly.
  const submissionLock = useRef(false);

  useEffect(() => {
    if (isAuthenticated) {
      router.replace("/");
    }
  }, [isAuthenticated, router]);

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();

    if (submissionLock.current) {
      return;
    }

    setValidationError(null);
    setApiError(null);

    const normalizedName = displayName.trim();
    const normalizedEmail = email.trim();

    if (!normalizedName || !normalizedEmail || !password || !confirmPassword) {
      setValidationError("Please complete all required fields.");
      return;
    }

    if (!EMAIL_PATTERN.test(normalizedEmail)) {
      setValidationError("Please enter a valid email address.");
      return;
    }

    if (password.length < 12 || password.length > 128) {
      setValidationError(
        "Password must contain between 12 and 128 characters.",
      );
      return;
    }

    if (password !== confirmPassword) {
      setValidationError("Passwords do not match.");
      return;
    }

    submissionLock.current = true;
    setIsSubmitting(true);

    try {
      await register({
        display_name: normalizedName,
        email: normalizedEmail,
        password,
      });

      // AuthProvider stores the actual returned user and authenticated state.
      // The backend has already established the session.
      router.replace("/");
    } catch (err) {
      setApiError(
        err instanceof Error
          ? err.message
          : "Registration failed. Please try again.",
      );
    } finally {
      submissionLock.current = false;
      setIsSubmitting(false);
    }
  };

  if (isLoading || isAuthenticated) {
    return (
      <main className="min-h-screen bg-zinc-50 text-zinc-900 dark:bg-zinc-950 dark:text-zinc-50">
        <Navbar />
        <div className="flex min-h-[60vh] items-center justify-center px-6">
          <p className="text-sm text-zinc-500">
            {isAuthenticated
              ? "Redirecting..."
              : "Checking your session..."}
          </p>
        </div>
      </main>
    );
  }

  return (
    <main className="min-h-screen bg-zinc-50 text-zinc-900 dark:bg-zinc-950 dark:text-zinc-50">
      <Navbar />

      <section className="flex min-h-[75vh] items-center justify-center px-4 py-12 sm:px-6 md:px-10">
        <div className="w-full max-w-md">
          <div className="rounded-[28px] border border-zinc-200 bg-white p-6 shadow-sm dark:border-zinc-800 dark:bg-zinc-900 sm:p-8">
            <div className="mb-8">
              <p className="text-sm font-medium uppercase tracking-[0.2em] text-zinc-500">
                Get Started
              </p>

              <h1 className="mt-3 text-3xl font-semibold tracking-tight">
                Create your account.
              </h1>

              <p className="mt-3 leading-7 text-zinc-500 dark:text-zinc-400">
                Join SHASHIN and start learning, practising and improving
                your photography.
              </p>
            </div>

            <form onSubmit={handleSubmit} className="space-y-5" noValidate>
              <div>
                <label
                  htmlFor="displayName"
                  className="mb-2 block text-sm font-medium"
                >
                  Full Name
                </label>

                <input
                  id="displayName"
                  name="displayName"
                  type="text"
                  autoComplete="name"
                  required
                  maxLength={100}
                  value={displayName}
                  onChange={(event) => {
                    setDisplayName(event.target.value);
                    setValidationError(null);
                    setApiError(null);
                  }}
                  placeholder="Enter your full name"
                  disabled={isSubmitting}
                  aria-invalid={Boolean(validationError)}
                  className="w-full rounded-xl border border-zinc-200 bg-white px-4 py-3 text-sm outline-none transition placeholder:text-zinc-400 focus:border-zinc-500 focus-visible:ring-2 focus-visible:ring-amber-600 disabled:opacity-60 dark:border-zinc-700 dark:bg-zinc-950 dark:focus:border-zinc-400"
                />
              </div>

              <div>
                <label
                  htmlFor="email"
                  className="mb-2 block text-sm font-medium"
                >
                  Email Address
                </label>

                <input
                  id="email"
                  name="email"
                  type="email"
                  autoComplete="email"
                  required
                  value={email}
                  onChange={(event) => {
                    setEmail(event.target.value);
                    setValidationError(null);
                    setApiError(null);
                  }}
                  placeholder="you@example.com"
                  disabled={isSubmitting}
                  className="w-full rounded-xl border border-zinc-200 bg-white px-4 py-3 text-sm outline-none transition placeholder:text-zinc-400 focus:border-zinc-500 focus-visible:ring-2 focus-visible:ring-amber-600 disabled:opacity-60 dark:border-zinc-700 dark:bg-zinc-950 dark:focus:border-zinc-400"
                />
              </div>

              <div>
                <label
                  htmlFor="password"
                  className="mb-2 block text-sm font-medium"
                >
                  Password
                </label>

                <input
                  id="password"
                  name="password"
                  type="password"
                  autoComplete="new-password"
                  required
                  minLength={12}
                  maxLength={128}
                  value={password}
                  onChange={(event) => {
                    setPassword(event.target.value);
                    setValidationError(null);
                    setApiError(null);
                  }}
                  placeholder="Create a password"
                  disabled={isSubmitting}
                  className="w-full rounded-xl border border-zinc-200 bg-white px-4 py-3 text-sm outline-none transition placeholder:text-zinc-400 focus:border-zinc-500 focus-visible:ring-2 focus-visible:ring-amber-600 disabled:opacity-60 dark:border-zinc-700 dark:bg-zinc-950 dark:focus:border-zinc-400"
                />

                <p className="mt-2 text-xs text-zinc-500 dark:text-zinc-400">
                  Use between 12 and 128 characters.
                </p>
              </div>

              <div>
                <label
                  htmlFor="confirmPassword"
                  className="mb-2 block text-sm font-medium"
                >
                  Confirm Password
                </label>

                <input
                  id="confirmPassword"
                  name="confirmPassword"
                  type="password"
                  autoComplete="new-password"
                  required
                  value={confirmPassword}
                  onChange={(event) => {
                    setConfirmPassword(event.target.value);
                    setValidationError(null);
                    setApiError(null);
                  }}
                  placeholder="Re-enter your password"
                  disabled={isSubmitting}
                  className="w-full rounded-xl border border-zinc-200 bg-white px-4 py-3 text-sm outline-none transition placeholder:text-zinc-400 focus:border-zinc-500 focus-visible:ring-2 focus-visible:ring-amber-600 disabled:opacity-60 dark:border-zinc-700 dark:bg-zinc-950 dark:focus:border-zinc-400"
                />
              </div>

              {(validationError || apiError || error) && (
                <div
                  role="alert"
                  aria-live="polite"
                  className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700 dark:border-red-900 dark:bg-red-950/40 dark:text-red-300"
                >
                  {validationError || apiError || error}
                </div>
              )}

              <button
                type="submit"
                disabled={isSubmitting}
                className="w-full rounded-full bg-zinc-950 px-6 py-3.5 text-sm font-medium text-white transition hover:bg-zinc-800 disabled:cursor-not-allowed disabled:opacity-60 dark:bg-white dark:text-zinc-950 dark:hover:bg-zinc-200"
              >
                {isSubmitting ? "Creating account..." : "Create Account"}
              </button>
            </form>

            <div className="mt-8 border-t border-zinc-200 pt-6 text-center dark:border-zinc-800">
              <p className="text-sm text-zinc-500 dark:text-zinc-400">
                Already have an account?{" "}
                <Link
                  href="/login"
                  className="font-medium text-zinc-950 underline underline-offset-4 transition hover:text-zinc-600 dark:text-white dark:hover:text-zinc-300"
                >
                  Sign In
                </Link>
              </p>
            </div>
          </div>
        </div>
      </section>
    </main>
  );
}
