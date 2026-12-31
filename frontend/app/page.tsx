"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import Navbar from "./components/Navbar";
import { useAuth } from "./providers/auth-provider";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL?.replace(/\/+$/, "");

type BackendStatus = "checking" | "connected" | "offline";

const journeySteps = [
  {
    number: "01",
    eyebrow: "LOOK CLOSER",
    title: "Analyze",
    description:
      "Start with the photograph you made. Explore exposure, focus and the visual details that shape the image.",
    note: "A closer reading of your frame",
  },
  {
    number: "02",
    eyebrow: "MAKE SENSE OF IT",
    title: "Understand",
    description:
      "Go beyond a score. Learn what the camera captured, what worked and what could be approached differently.",
    note: "Clear explanations, grounded in your photo",
  },
  {
    number: "03",
    eyebrow: "TAKE THE NEXT SHOT",
    title: "Improve",
    description:
      "Turn observations into practical ideas you can carry into your next photography session.",
    note: "Small lessons for your next frame",
  },
];

const capabilities = [
  {
    index: "01",
    title: "Photo analysis",
    description:
      "Explore technical details and visual signals in your own photographs.",
    state: "AVAILABLE",
    href: "/analyze",
  },
  {
    index: "02",
    title: "Photography guide",
    description:
      "Build your understanding of light, exposure, focus and composition.",
    state: "COMING SOON",
  },
  {
    index: "03",
    title: "Practice challenges",
    description:
      "Put ideas into action with focused exercises for your camera and eye.",
    state: "COMING SOON",
  },
  {
    index: "04",
    title: "Your progress",
    description:
      "Follow the skills and habits you develop as you keep making photographs.",
    state: "COMING SOON",
  },
];

function ApertureMark({ className = "h-6 w-6" }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 48 48"
      fill="none"
      className={className}
      aria-hidden="true"
    >
      <circle cx="24" cy="24" r="19" stroke="currentColor" strokeWidth="1.2" />
      <circle cx="24" cy="24" r="8" stroke="currentColor" strokeWidth="1.2" />
      <path
        d="M24 5v11m0 16v11M5 24h11m16 0h11M10.6 10.6l7.8 7.8m11.2 11.2 7.8 7.8m0-26.8-7.8 7.8m-11.2 11.2-7.8 7.8"
        stroke="currentColor"
        strokeWidth="1.2"
        strokeLinecap="round"
      />
    </svg>
  );
}

function HeroArtwork() {
  return (
    <div
      className="relative isolate min-h-[360px] overflow-hidden rounded-[1.6rem] border border-white/15 bg-[#252722] text-[#f7f0e5] shadow-[0_30px_90px_rgba(0,0,0,0.24)] sm:min-h-[470px] lg:min-h-[560px]"
      aria-label="Abstract photographic landscape artwork"
      role="img"
    >
      <div className="absolute inset-0 bg-[radial-gradient(ellipse_at_70%_28%,rgba(224,174,111,0.34),transparent_34%),linear-gradient(145deg,#3c4038_0%,#242923_48%,#151817_100%)]" />
      <div className="absolute -right-12 top-10 h-64 w-64 rounded-full border border-[#f0d2a5]/25 sm:right-8 sm:top-12 sm:h-80 sm:w-80" />
      <div className="absolute -right-2 top-20 h-48 w-48 rounded-full border border-[#f0d2a5]/20 sm:right-18 sm:top-20 sm:h-64 sm:w-64" />
      <div className="absolute right-12 top-32 h-28 w-28 rounded-full bg-[#e9bd83]/80 blur-[1px] sm:right-36 sm:top-36 sm:h-36 sm:w-36" />
      <div className="absolute inset-x-0 bottom-0 h-[68%] bg-[linear-gradient(155deg,transparent_0_24%,rgba(13,19,18,0.2)_24.2%),linear-gradient(155deg,transparent_0_34%,#252d2a_34.2%)] [clip-path:polygon(0_45%,18%_20%,32%_42%,53%_0,72%_38%,86%_16%,100%_43%,100%_100%,0_100%)]" />
      <div className="absolute inset-x-0 bottom-0 h-[44%] bg-[#141b19]/85 [clip-path:polygon(0_36%,22%_0,39%_34%,60%_9%,78%_42%,100%_12%,100%_100%,0_100%)]" />
      <div className="absolute inset-x-0 bottom-0 h-24 bg-gradient-to-t from-[#101513]/90 to-transparent" />
      <div className="absolute left-5 top-5 flex items-center gap-2 rounded-full border border-white/20 bg-black/20 px-3 py-2 text-[10px] font-medium uppercase tracking-[0.2em] text-white/80 backdrop-blur-md sm:left-7 sm:top-7">
        <span className="h-1.5 w-1.5 rounded-full bg-[#edc58f]" />
        See the photograph differently
      </div>
      <div className="absolute bottom-5 left-5 right-5 flex items-end justify-between gap-4 sm:bottom-7 sm:left-7 sm:right-7">
        <div>
          <p className="text-[10px] uppercase tracking-[0.24em] text-white/55">
            THE ART OF OBSERVATION
          </p>
          <p className="mt-2 max-w-xs text-xl font-medium leading-tight tracking-tight sm:text-2xl">
            Every frame has something to teach you.
          </p>
        </div>
        <div className="hidden h-12 w-12 shrink-0 items-center justify-center rounded-full border border-white/30 text-[#f0d2a5] sm:flex">
          <ApertureMark />
        </div>
      </div>
    </div>
  );
}

export default function Home() {
  const { user, status } = useAuth();
  const [backendStatus, setBackendStatus] = useState<BackendStatus>("checking");

  useEffect(() => {
    let cancelled = false;

    const checkBackend = async () => {
      try {
        if (!API_BASE_URL) {
          throw new Error("NEXT_PUBLIC_API_URL is not configured");
        }

        const response = await fetch(`${API_BASE_URL}/health`);

        if (!response.ok) {
          throw new Error("Backend request failed");
        }

        const data = await response.json();

        if (!cancelled) {
          setBackendStatus(data.status === "healthy" ? "connected" : "offline");
        }
      } catch (error) {
        if (!cancelled) {
          console.error("Could not connect to SHASHIN API:", error);
          setBackendStatus("offline");
        }
      }
    };

    void checkBackend();

    return () => {
      cancelled = true;
    };
  }, []);

  const displayName = user?.display_name?.trim();

  return (
    <main id="main-content" className="min-h-screen overflow-hidden bg-background text-foreground">
      <Navbar />

      <section className="relative px-4 pb-16 pt-8 sm:px-6 sm:pb-20 sm:pt-12 lg:px-8 lg:pb-28 lg:pt-16">
        <div className="pointer-events-none absolute -left-48 top-24 h-96 w-96 rounded-full bg-primary/5 blur-3xl" />
        <div className="relative mx-auto grid max-w-7xl items-center gap-10 lg:grid-cols-[0.92fr_1.08fr] lg:gap-12">
          <div className="relative z-10">
            {status === "authenticated" && displayName && (
              <p className="mb-7 text-sm font-medium text-muted-foreground">
                Welcome back, {displayName}.
              </p>
            )}

            <p className="mb-5 flex items-center gap-3 text-[11px] font-semibold uppercase tracking-[0.24em] text-primary sm:text-xs">
              <span className="h-px w-8 bg-primary" />
              Your intelligent photography companion
            </p>

            <h1 className="max-w-2xl text-[clamp(2.8rem,6.2vw,5.7rem)] font-medium leading-[0.99] tracking-[-0.055em] text-foreground">
              See more in
              <span className="block font-serif italic font-normal text-primary">
                every frame.
              </span>
            </h1>

            <p className="mt-7 max-w-xl text-base leading-8 text-muted-foreground sm:text-lg">
              Your photograph is more than the final image. SHASHIN helps you
              understand how it came together, learn from what you captured and
              make your next shot with intention.
            </p>

            <div className="mt-9 flex flex-col gap-3 sm:flex-row sm:items-center">
              <Link
                href="/analyze"
                className="group inline-flex min-h-14 items-center justify-center gap-4 rounded-full bg-primary px-7 py-4 text-sm font-semibold text-primary-foreground shadow-[0_12px_32px_rgba(166,110,50,0.2)] transition duration-300 hover:-translate-y-0.5 hover:shadow-[0_18px_40px_rgba(166,110,50,0.28)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background motion-reduce:transform-none"
              >
                Analyze a Photo
                <span aria-hidden="true" className="transition-transform duration-300 group-hover:translate-x-1 motion-reduce:transform-none">
                  ↗
                </span>
              </Link>
              <a
                href="#the-shashin-approach"
                className="inline-flex min-h-12 items-center justify-center rounded-full px-5 text-sm font-medium text-muted-foreground transition hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring"
              >
                Discover the approach
                <span aria-hidden="true" className="ml-2">↓</span>
              </a>
            </div>

            <div className="mt-10 flex items-center gap-3 border-t border-border pt-6">
              <span className="flex h-9 w-9 items-center justify-center rounded-full border border-primary/25 bg-primary/10 text-primary">
                <ApertureMark className="h-5 w-5" />
              </span>
              <p className="text-xs leading-5 text-muted-foreground">
                Made for curious photographers.
                <span className="block text-foreground">Learn from the photographs you make.</span>
              </p>
            </div>
          </div>

          <div className="relative">
            <HeroArtwork />
            <div className="pointer-events-none absolute -bottom-5 -left-4 -z-10 h-32 w-32 rounded-full border border-primary/20 sm:-bottom-8 sm:-left-8 sm:h-44 sm:w-44" />
          </div>
        </div>
      </section>

      <section id="the-shashin-approach" className="border-y border-border bg-surface-secondary/60 px-4 py-20 sm:px-6 sm:py-24 lg:px-8">
        <div className="mx-auto grid max-w-7xl gap-10 lg:grid-cols-[0.78fr_1.22fr] lg:gap-16">
          <div className="max-w-lg">
            <p className="text-[11px] font-semibold uppercase tracking-[0.24em] text-primary">
              A DIFFERENT WAY TO LEARN
            </p>
            <h2 className="mt-5 text-4xl font-medium leading-[1.08] tracking-[-0.04em] sm:text-5xl">
              Your camera made the image.
              <span className="block font-serif italic font-normal text-muted-foreground">
                Now understand it.
              </span>
            </h2>
            <p className="mt-6 text-base leading-8 text-muted-foreground">
              Photography grows through observation. SHASHIN connects the
              technical details of a photograph with explanations that help
              you make more deliberate creative decisions.
            </p>
          </div>

          <div className="grid gap-0 md:grid-cols-3">
            {journeySteps.map((step, index) => (
              <article
                key={step.number}
                className="group relative border-t border-border py-7 md:border-l md:border-t-0 md:px-6 md:py-2 first:md:border-l-0 first:md:pl-0 last:md:pr-0"
              >
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold tracking-[0.2em] text-primary">
                    {step.number}
                  </span>
                  <span className="text-xs text-muted-foreground">
                    {index === 0 ? "01 / 03" : index === 1 ? "02 / 03" : "03 / 03"}
                  </span>
                </div>
                <p className="mt-9 text-[10px] font-semibold uppercase tracking-[0.2em] text-muted-foreground">
                  {step.eyebrow}
                </p>
                <h3 className="mt-3 text-2xl font-medium tracking-tight">
                  {step.title}
                </h3>
                <p className="mt-4 text-sm leading-7 text-muted-foreground">
                  {step.description}
                </p>
                <p className="mt-6 border-t border-border pt-4 text-xs leading-5 text-foreground/80">
                  {step.note}
                </p>
              </article>
            ))}
          </div>
        </div>
      </section>

      <section className="px-4 py-20 sm:px-6 sm:py-24 lg:px-8">
        <div className="mx-auto max-w-7xl">
          <div className="mb-10 flex flex-col justify-between gap-5 md:flex-row md:items-end">
            <div className="max-w-2xl">
              <p className="text-[11px] font-semibold uppercase tracking-[0.24em] text-primary">
                INSIDE YOUR PHOTOGRAPHY PRACTICE
              </p>
              <h2 className="mt-4 text-4xl font-medium tracking-[-0.04em] sm:text-5xl">
                A space to look closer.
              </h2>
            </div>
            <p className="max-w-md text-sm leading-7 text-muted-foreground">
              Start with what is available today. The rest of the journey will
              grow as SHASHIN grows.
            </p>
          </div>

          <div className="grid gap-4 lg:grid-cols-12">
            <Link
              href="/analyze"
              className="group relative isolate flex min-h-[390px] flex-col justify-between overflow-hidden rounded-[1.6rem] bg-[#282b26] p-7 text-[#f8f2e8] shadow-soft transition duration-300 hover:-translate-y-1 hover:shadow-raised focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring sm:p-10 lg:col-span-7"
            >
              <div className="absolute inset-0 -z-10 bg-[radial-gradient(ellipse_at_75%_20%,rgba(239,197,142,0.25),transparent_35%),linear-gradient(135deg,#343a32,#171b19)]" />
              <div className="absolute -right-12 top-16 -z-10 h-64 w-64 rounded-full border border-[#efc58e]/25 transition-transform duration-700 group-hover:scale-110 motion-reduce:transform-none sm:h-80 sm:w-80" />
              <div className="absolute -right-2 top-28 -z-10 h-48 w-48 rounded-full border border-[#efc58e]/20 sm:h-64 sm:w-64" />
              <div className="flex items-start justify-between gap-4">
                <span className="rounded-full border border-white/20 bg-white/5 px-3 py-2 text-[10px] font-semibold uppercase tracking-[0.2em] text-[#efc58e]">
                  Available now
                </span>
                <span className="flex h-11 w-11 items-center justify-center rounded-full border border-white/25 text-xl transition-transform duration-300 group-hover:translate-x-1 group-hover:-translate-y-1">
                  ↗
                </span>
              </div>
              <div className="max-w-lg">
                <p className="text-[10px] font-semibold uppercase tracking-[0.22em] text-white/55">
                  YOUR NEXT STEP
                </p>
                <h3 className="mt-3 text-3xl font-medium tracking-tight sm:text-4xl">
                  Give your photograph a closer look.
                </h3>
                <p className="mt-4 max-w-md text-sm leading-7 text-white/70">
                  Upload an image and explore the technical details behind the
                  moment you captured.
                </p>
                <span className="mt-7 inline-flex items-center gap-3 text-sm font-semibold text-[#efc58e]">
                  Analyze Photo <span aria-hidden="true">→</span>
                </span>
              </div>
            </Link>

            <div className="grid gap-4 sm:grid-cols-2 lg:col-span-5 lg:grid-cols-1">
              {capabilities.slice(1).map((feature) => (
                <article
                  key={feature.index}
                  aria-label={`${feature.title}, coming soon`}
                  className="flex min-h-[120px] flex-col justify-between rounded-[1.4rem] border border-border bg-surface p-6 transition duration-300 hover:border-primary/40 hover:bg-surface-secondary/60 sm:p-7"
                >
                  <div className="flex items-center justify-between gap-3">
                    <span className="text-xs font-semibold tracking-[0.18em] text-muted-foreground">
                      {feature.index}
                    </span>
                    <span className="rounded-full border border-border px-3 py-1 text-[9px] font-semibold uppercase tracking-[0.16em] text-muted-foreground">
                      {feature.state}
                    </span>
                  </div>
                  <div className="mt-5">
                    <h3 className="text-lg font-medium tracking-tight">
                      {feature.title}
                    </h3>
                    <p className="mt-2 text-xs leading-6 text-muted-foreground">
                      {feature.description}
                    </p>
                  </div>
                </article>
              ))}
            </div>
          </div>
        </div>
      </section>

      <section className="px-4 pb-20 sm:px-6 sm:pb-28 lg:px-8">
        <div className="mx-auto max-w-7xl overflow-hidden rounded-[1.7rem] border border-border bg-surface-secondary px-6 py-12 sm:px-10 sm:py-16 lg:px-16">
          <div className="grid items-end gap-8 md:grid-cols-[1fr_auto]">
            <div className="max-w-3xl">
              <p className="text-[11px] font-semibold uppercase tracking-[0.24em] text-primary">
                THE NEXT FRAME IS YOURS
              </p>
              <h2 className="mt-5 text-4xl font-medium leading-[1.05] tracking-[-0.045em] sm:text-5xl lg:text-6xl">
                Make every photograph
                <span className="block font-serif italic font-normal text-primary">
                  part of your learning.
                </span>
              </h2>
              <p className="mt-6 max-w-xl text-sm leading-7 text-muted-foreground sm:text-base">
                Bring a photograph. Bring your curiosity. Start discovering
                what your images can teach you.
              </p>
            </div>
            <Link
              href="/analyze"
              className="inline-flex min-h-14 items-center justify-center gap-4 self-start rounded-full bg-primary px-7 py-4 text-sm font-semibold text-primary-foreground transition duration-300 hover:-translate-y-0.5 hover:shadow-raised focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-focus-ring focus-visible:ring-offset-2 focus-visible:ring-offset-surface-secondary motion-reduce:transform-none"
            >
              Start with a Photo <span aria-hidden="true">↗</span>
            </Link>
          </div>
        </div>
      </section>

      <footer className="border-t border-border px-4 py-7 sm:px-6 lg:px-8">
        <div className="mx-auto flex max-w-7xl flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-center gap-3">
            <span className="flex h-8 w-8 items-center justify-center rounded-xl border border-primary/25 bg-primary/10 text-primary">
              <ApertureMark className="h-5 w-5" />
            </span>
            <span className="text-xs font-semibold tracking-[0.18em]">SHASHIN</span>
          </div>
          <div
            className="flex items-center gap-2 text-xs text-muted-foreground"
            aria-live="polite"
            aria-atomic="true"
          >
            <span
              aria-hidden="true"
              className={`h-2 w-2 rounded-full ${
                backendStatus === "connected"
                  ? "bg-success"
                  : backendStatus === "offline"
                    ? "bg-danger"
                    : "bg-warning"
              }`}
            />
            <span>
              {backendStatus === "connected"
                ? "System connected"
                : backendStatus === "offline"
                  ? "System offline"
                  : "Checking system connection"}
            </span>
          </div>
        </div>
      </footer>
    </main>
  );
}
