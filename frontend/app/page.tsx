"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import Navbar from "./components/Navbar";

export default function Home() {
  const [backendStatus, setBackendStatus] = useState<
    "checking" | "connected" | "offline"
  >("checking");

  useEffect(() => {
    const checkBackend = async () => {
      try {
        const response = await fetch("http://localhost:8000/health");
        if (!response.ok) {
          throw new Error("Backend request failed");
        }

        const data = await response.json();

        if (data.status === "healthy") {
          setBackendStatus("connected");
        } else {
          setBackendStatus("offline");
        }
      } catch (error) {
        console.error("Could not connect to SHASHIN API:", error);
        setBackendStatus("offline");
      }
    };

    checkBackend();
  }, []);

  return (
    <main className="min-h-screen bg-zinc-50 text-zinc-900 dark:bg-zinc-950 dark:text-zinc-50">
      <Navbar />

      {/* Hero Section */}
      <section className="px-6 py-16 md:px-10 lg:px-16">
        <div className="mx-auto max-w-7xl">
          <div className="min-h-[600px] overflow-hidden rounded-[32px] bg-zinc-900 px-8 py-16 md:px-16 md:py-24">
            <div className="max-w-4xl">
              <p className="mb-6 text-sm font-medium uppercase tracking-[0.2em] text-zinc-400">
                Your Photography Journey
              </p>

              <h1 className="max-w-4xl text-5xl font-semibold leading-[1.05] tracking-tight text-white md:text-7xl lg:text-8xl">
                Understand your photography.
                <br />
                Improve through every shot.
              </h1>

              <p className="mt-8 max-w-2xl text-lg leading-8 text-zinc-400 md:text-xl">
                SHASHIN analyzes your photographs, explains what happened, and
                helps you decide what to practice next.
              </p>

              <Link
                href="/analyze"
                className="mt-10 inline-block rounded-full bg-white px-7 py-4 text-base font-medium text-zinc-900 transition hover:bg-zinc-200"
              >
                Analyze a Photo →
              </Link>
            </div>
          </div>
        </div>
      </section>

      {/* Introduction */}
      <section className="px-6 py-16 md:px-10 lg:px-16">
        <div className="mx-auto grid max-w-7xl gap-8 md:grid-cols-3">
          <div className="rounded-3xl border border-zinc-200 bg-white p-8 dark:border-zinc-800 dark:bg-zinc-900">
            <p className="mb-4 text-sm font-medium text-zinc-500">01</p>

            <h2 className="text-2xl font-semibold">Analyze</h2>

            <p className="mt-4 leading-7 text-zinc-500 dark:text-zinc-400">
              Upload your photograph and understand what is happening inside
              the image.
            </p>
          </div>

          <div className="rounded-3xl border border-zinc-200 bg-white p-8 dark:border-zinc-800 dark:bg-zinc-900">
            <p className="mb-4 text-sm font-medium text-zinc-500">02</p>

            <h2 className="text-2xl font-semibold">Understand</h2>

            <p className="mt-4 leading-7 text-zinc-500 dark:text-zinc-400">
              Learn why your photo works or does not work, using your own
              photographs as examples.
            </p>
          </div>

          <div className="rounded-3xl border border-zinc-200 bg-white p-8 dark:border-zinc-800 dark:bg-zinc-900">
            <p className="mb-4 text-sm font-medium text-zinc-500">03</p>

            <h2 className="text-2xl font-semibold">Improve</h2>

            <p className="mt-4 leading-7 text-zinc-500 dark:text-zinc-400">
              Get personalized practice recommendations based on your
              photography.
            </p>
          </div>
        </div>
      </section>

      {/* Backend Status */}
      <section className="px-6 pb-16 md:px-10 lg:px-16">
        <div className="mx-auto max-w-7xl">
          <div className="rounded-3xl border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-zinc-900">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-sm font-medium text-zinc-500">
                  SHASHIN SYSTEM
                </p>

                <h2 className="mt-1 text-lg font-semibold">
                  Backend connection
                </h2>
              </div>

              <div className="flex items-center gap-2">
                <span
                  className={`h-2.5 w-2.5 rounded-full ${
                    backendStatus === "connected"
                      ? "bg-green-500"
                      : backendStatus === "offline"
                        ? "bg-red-500"
                        : "bg-yellow-500"
                  }`}
                />

                <span className="text-sm font-medium">
                  {backendStatus === "connected"
                    ? "Connected"
                    : backendStatus === "offline"
                      ? "Offline"
                      : "Checking..."}
                </span>
              </div>
            </div>
          </div>
        </div>
      </section>
    </main>
  );
}