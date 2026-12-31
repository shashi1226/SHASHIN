"use client";

import Image from "next/image";
import { useEffect, useRef, useState } from "react";
import type { AnalysisResultData, PhotoInspection } from "../types/analysis";
import { getCsrfToken } from "../lib/auth-api";

type AnalysisResultProps = {
  data: AnalysisResultData;
  photoInfo: PhotoInspection | null;
  imageUrl: string;
  onAnalyzeAnother: () => void;
};

/** A restrained circular indicator for the existing 0–100 score value. */
function OverallScoreRing({ score }: { score: number }) {
  const [progress, setProgress] = useState(0);
  const visualScore = Math.max(0, Math.min(100, score));
  const circumference = 2 * Math.PI * 46;

  useEffect(() => {
    const frame = window.requestAnimationFrame(() => {
      setProgress(visualScore);
    });

    return () => window.cancelAnimationFrame(frame);
  }, [visualScore]);

  return (
    <div
      className="relative grid size-28 shrink-0 place-items-center sm:size-32"
      role="progressbar"
      aria-label="Overall photography score"
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={score}
    >
      <svg
        viewBox="0 0 104 104"
        className="absolute inset-0 size-full -rotate-90"
        aria-hidden="true"
      >
        <circle
          cx="52"
          cy="52"
          r="46"
          fill="none"
          stroke="var(--border-strong)"
          strokeWidth="5"
          opacity="0.55"
        />
        <circle
          cx="52"
          cy="52"
          r="46"
          fill="none"
          stroke="var(--primary)"
          strokeWidth="5"
          strokeLinecap="round"
          strokeDasharray={circumference}
          strokeDashoffset={circumference * (1 - progress / 100)}
          className="transition-[stroke-dashoffset] duration-700 ease-out motion-reduce:transition-none"
        />
      </svg>
      <div className="text-center">
        <p className="text-3xl font-semibold tracking-tight tabular-nums text-zinc-950 dark:text-zinc-50">
          {score}
        </p>
        <p className="text-xs font-medium text-zinc-500">out of 100</p>
      </div>
    </div>
  );
}

/** Animated horizontal indicator; the displayed score remains the source value. */
function ScoreProgressBar({ score, label }: { score: number; label: string }) {
  const [progress, setProgress] = useState(0);
  const visualScore = Math.max(0, Math.min(100, score));

  useEffect(() => {
    const frame = window.requestAnimationFrame(() => {
      setProgress(visualScore);
    });

    return () => window.cancelAnimationFrame(frame);
  }, [visualScore]);

  return (
    <div
      className="mt-4 h-2 overflow-hidden rounded-full bg-zinc-200 dark:bg-zinc-800"
      role="progressbar"
      aria-label={`${label} score`}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={score}
    >
      <div
        className="h-full rounded-full bg-[var(--primary)] transition-[width] duration-700 ease-out motion-reduce:transition-none"
        style={{ width: `${progress}%` }}
      />
    </div>
  );
}

export default function AnalysisResult({
  data,
  photoInfo,
  imageUrl,
  onAnalyzeAnother,
}: AnalysisResultProps) {
  const ai = data.ai_coaching?.coaching;
  const [showAskShashin, setShowAskShashin] = useState(false);
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");
  const [askError, setAskError] = useState("");
  const [isAsking, setIsAsking] = useState(false);
  const askInFlightRef = useRef(false);

  const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL?.replace(/\/+$/, "");

  const handleAskShashin = async () => {
    const trimmedQuestion = question.trim();

    if (!trimmedQuestion || askInFlightRef.current) return;

    if (!photoInfo) {
      setAskError("Photo analysis data is not available. Please analyze the photo again.");
      return;
    }

    askInFlightRef.current = true;
    setIsAsking(true);
    setAnswer("");
    setAskError("");

    try {
      if (!API_BASE_URL) {
        throw new Error("NEXT_PUBLIC_API_URL is not configured.");
      }
      const csrfToken = getCsrfToken();
      if (!csrfToken) {
        throw new Error("Your secure session is not ready. Please refresh the page and sign in again.");
      }

      const response = await fetch(`${API_BASE_URL}/api/v1/ai/ask`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRF-Token": csrfToken,
        },
        credentials: "include",
        body: JSON.stringify({
          question: trimmedQuestion,
          analysis_data: photoInfo,
        }),
      });

      const result = await response.json();

      if (!response.ok || result.status !== "success" || !result.answer) {
        throw new Error(
          result.message || "SHASHIN could not answer your question. Please try again.",
        );
      }

      setAnswer(result.answer);
    } catch (error) {
      console.error("SHASHIN Ask request failed.");
      setAskError(
        error instanceof Error
          ? error.message
          : "Something went wrong while asking SHASHIN.",
      );
    } finally {
      askInFlightRef.current = false;
      setIsAsking(false);
    }
  };

  const suggestedQuestions = [
    "Why is my photo not sharp?",
    "Are my camera settings good?",
    "What should I change next time?",
  ];

  return (
    <div className="space-y-10">
      {/* ================================================= */}
      {/* PHOTOGRAPHY HERO */}
      {/* ================================================= */}

      <section className="overflow-hidden rounded-[32px] border border-zinc-200 bg-white dark:border-zinc-800 dark:bg-zinc-900">
        <div className="grid lg:grid-cols-[1.5fr_1fr]">
          <div className="flex min-h-[280px] items-center justify-center bg-zinc-950 p-4 sm:p-6">
            <Image
              src={imageUrl}
              alt={photoInfo?.filename ?? "Analyzed photograph"}
              width={photoInfo?.image.width || 1600}
              height={photoInfo?.image.height || 1200}
              unoptimized
              className="max-h-[560px] w-full rounded-2xl object-contain"
              style={{ height: "auto", width: "100%" }}
            />
          </div>

          <div className="flex flex-col justify-between gap-8 p-6 sm:p-8">
            <div>
              <p className="text-sm font-medium uppercase tracking-[0.15em] text-zinc-500">
                Analyzed Photograph
              </p>

              <h1 className="mt-2 break-all text-2xl font-semibold">
                {photoInfo?.filename ?? "Photograph"}
              </h1>

              <div className="mt-6 space-y-3 text-sm">
                <div>
                  <p className="text-zinc-500">Camera</p>
                  <p className="mt-1 font-medium">
                    {photoInfo?.exif.Model ??
                      photoInfo?.exif.Make ??
                      "Camera information unavailable"}
                  </p>
                </div>

                {photoInfo?.exif.LensModel && (
                  <div>
                    <p className="text-zinc-500">Lens</p>
                    <p className="mt-1 font-medium">{photoInfo.exif.LensModel}</p>
                  </div>
                )}

                {photoInfo?.exif.DateTimeOriginal && (
                  <div>
                    <p className="text-zinc-500">Captured</p>
                    <p className="mt-1 font-medium">
                      {photoInfo.exif.DateTimeOriginal}
                    </p>
                  </div>
                )}

                {photoInfo?.image.width && photoInfo?.image.height && (
                  <div>
                    <p className="text-zinc-500">Image dimensions</p>
                    <p className="mt-1 font-medium">
                      {photoInfo.image.width} × {photoInfo.image.height} px
                    </p>
                  </div>
                )}
              </div>

              <div className="mt-6 grid grid-cols-2 gap-3">
                {[
                  { label: "ISO", value: photoInfo?.exif.ISO },
                  { label: "Aperture", value: photoInfo?.exif.Aperture },
                  { label: "Shutter", value: photoInfo?.exif.ShutterSpeed },
                  { label: "Focal Length", value: photoInfo?.exif.FocalLength },
                ].map((item) => (
                  <div
                    key={item.label}
                    className="rounded-2xl bg-zinc-50 p-4 dark:bg-zinc-950"
                  >
                    <p className="text-xs uppercase tracking-wider text-zinc-500">
                      {item.label}
                    </p>
                    <p className="mt-1 font-semibold">{item.value ?? "—"}</p>
                  </div>
                ))}
              </div>
            </div>

            <div className="rounded-3xl border border-zinc-200 bg-zinc-50 p-5 shadow-sm dark:border-zinc-700 dark:bg-zinc-950 sm:p-6">
              <div className="flex flex-col items-center gap-4 sm:flex-row sm:items-center">
                <OverallScoreRing score={data.overallScore} />
                <div className="min-w-0 text-center sm:text-left">
                  <p className="text-xs font-semibold uppercase tracking-[0.16em] text-zinc-500">
                    Overall Score
                  </p>
                  <p className="mt-2 text-sm leading-6 text-zinc-600 dark:text-zinc-300">
                    {ai?.summary ||
                      "SHASHIN has analyzed the technical characteristics of your photograph."}
                  </p>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* ================================================= */}
      {/* HEADER */}
      {/* ================================================= */}

      <div>
        <p className="text-sm font-medium text-zinc-500">SHASHIN ANALYSIS</p>

        <h2 className="mt-2 text-3xl font-semibold tracking-tight">
          Here is what I see in your photo.
        </h2>

        <p className="mt-2 text-zinc-500 dark:text-zinc-400">
          SHASHIN is learning how to understand your photograph.
        </p>
      </div>

      {/* ================================================= */}
      {/* SCORES */}
      {/* ================================================= */}

      <div>
        <h3 className="text-xl font-semibold">Technical & Composition</h3>

        <div className="mt-4 grid gap-4 sm:grid-cols-2">
          {data.scores.map((item) => (
            <div
              key={item.name}
              className="ui-transition rounded-2xl border border-zinc-200 bg-white p-5 shadow-sm hover:border-[var(--primary)]/50 hover:shadow-md dark:border-zinc-800 dark:bg-zinc-900"
            >
              <div className="flex items-start justify-between gap-4">
                <span className="font-medium text-zinc-700 dark:text-zinc-200">
                  {item.name}
                </span>
                <span className="shrink-0 text-lg font-semibold tabular-nums text-zinc-950 dark:text-zinc-50">
                  {item.score}
                  <span className="ml-1 text-xs font-medium text-zinc-500">/ 100</span>
                </span>
              </div>

              <ScoreProgressBar score={item.score} label={item.name} />
            </div>
          ))}
        </div>
      </div>

      {/* ================================================= */}
      {/* AI COACHING */}
      {/* ================================================= */}

      {ai && (
        <div className="space-y-6">
          {/* AI INTRO */}
          <div className="rounded-3xl border border-zinc-200 bg-zinc-50 p-6 dark:border-zinc-800 dark:bg-zinc-900">
            <p className="text-sm font-medium text-zinc-500">AI COACH</p>

            <h3 className="mt-2 text-2xl font-semibold">What SHASHIN thinks</h3>

            <p className="mt-3 leading-7 text-zinc-600 dark:text-zinc-300">
              {ai.summary}
            </p>
          </div>

          {/* ================================================= */}
          {/* LEARN FROM THIS PHOTO */}
          {/* ================================================= */}

          <div className="rounded-3xl border border-zinc-200 bg-zinc-50 p-6 dark:border-zinc-800 dark:bg-zinc-900">
            <p className="text-sm font-medium text-zinc-500">
              LEARN FROM THIS PHOTO
            </p>

            <h3 className="mt-2 text-2xl font-semibold">{ai.learning.title}</h3>

            <p className="mt-1 text-sm font-medium text-zinc-500 dark:text-zinc-400">
              {ai.learning.topic}
            </p>

            <p className="mt-4 leading-7 text-zinc-600 dark:text-zinc-300">
              {ai.learning.explanation}
            </p>

            {/* YOUR SETTINGS */}

            {ai.learning.your_settings?.length > 0 && (
              <div className="mt-6">
                <p className="text-sm font-medium text-zinc-500">
                  YOUR SETTINGS
                </p>

                <div className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                  {ai.learning.your_settings.map((setting, index) => (
                    <div
                      key={index}
                      className="rounded-2xl border border-zinc-200 bg-white p-4 dark:border-zinc-700 dark:bg-zinc-950"
                    >
                      <p className="text-xs text-zinc-500">{setting.label}</p>

                      <p className="mt-1 font-semibold">{setting.value}</p>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* WHAT TO TRY */}

            <div className="mt-6 rounded-2xl border border-zinc-200 bg-white p-5 dark:border-zinc-700 dark:bg-zinc-950">
              <p className="text-sm font-medium text-zinc-500">TRY THIS</p>

              <p className="mt-2 leading-7 text-zinc-600 dark:text-zinc-300">
                {ai.learning.what_to_try}
              </p>
            </div>
          </div>

          {/* WHAT WENT WELL */}
          <div className="rounded-3xl border border-zinc-200 p-6 dark:border-zinc-800">
            <h3 className="text-xl font-semibold">What you did well</h3>

            {ai.what_went_well?.length > 0 ? (
              <ul className="mt-4 space-y-3 text-zinc-600 dark:text-zinc-300">
                {ai.what_went_well.map((item, index) => (
                  <li key={index}>• {item}</li>
                ))}
              </ul>
            ) : (
              <p className="mt-4 text-zinc-500">
                No specific strengths detected.
              </p>
            )}
          </div>

          {/* WHAT TO IMPROVE */}
          <div className="rounded-3xl border border-zinc-200 p-6 dark:border-zinc-800">
            <h3 className="text-xl font-semibold">What you could improve</h3>

            {ai.what_to_improve?.length > 0 ? (
              <ul className="mt-4 space-y-3 text-zinc-600 dark:text-zinc-300">
                {ai.what_to_improve.map((item, index) => (
                  <li key={index}>• {item}</li>
                ))}
              </ul>
            ) : (
              <p className="mt-4 text-zinc-500">
                No major improvements detected.
              </p>
            )}
          </div>

          {/* WHY IT MATTERS */}
          <div className="rounded-3xl border border-zinc-200 bg-zinc-50 p-6 dark:border-zinc-800 dark:bg-zinc-900">
            <p className="text-sm font-medium text-zinc-500">
              WHY THIS MATTERS
            </p>

            <h3 className="mt-2 text-xl font-semibold">
              {ai.why_it_matters.title}
            </h3>

            <p className="mt-3 leading-7 text-zinc-600 dark:text-zinc-300">
              {ai.why_it_matters.explanation}
            </p>
          </div>

          {/* CAMERA ADVICE */}
          {ai.camera_advice?.length > 0 && (
            <div>
              <h3 className="text-xl font-semibold">
                Camera & Shooting Advice
              </h3>

              <div className="mt-4 space-y-4">
                {ai.camera_advice.map((advice, index) => (
                  <div
                    key={index}
                    className="rounded-2xl border border-zinc-200 p-6 dark:border-zinc-800"
                  >
                    <div className="flex items-center justify-between gap-4">
                      <h4 className="font-semibold">{advice.setting}</h4>
                    </div>

                    <p className="mt-3 text-zinc-700 dark:text-zinc-200">
                      {advice.recommendation}
                    </p>

                    <p className="mt-2 text-sm leading-6 text-zinc-500 dark:text-zinc-400">
                      {advice.reason}
                    </p>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* PRACTICE CHALLENGE */}
          <div className="rounded-3xl border border-zinc-200 p-6 dark:border-zinc-800">
            <p className="text-sm font-medium text-zinc-500">
              YOUR NEXT PRACTICE
            </p>

            <h3 className="mt-2 text-xl font-semibold">
              {ai.practice_challenge.title}
            </h3>

            <p className="mt-3 leading-7 text-zinc-600 dark:text-zinc-300">
              {ai.practice_challenge.description}
            </p>
          </div>
        </div>
      )}

      {/* ================================================= */}
      {/* FALLBACK - ORIGINAL ANALYSIS */}
      {/* ================================================= */}

      {!ai && (
        <>
          <div className="rounded-3xl border border-zinc-200 p-6 dark:border-zinc-800">
            <h3 className="text-xl font-semibold">What you did well</h3>

            {data.strengths.length > 0 ? (
              <ul className="mt-4 space-y-3 text-zinc-600 dark:text-zinc-300">
                {data.strengths.map((strength, index) => (
                  <li key={index}>• {strength}</li>
                ))}
              </ul>
            ) : (
              <p className="mt-4 text-zinc-500">
                No specific strengths were detected.
              </p>
            )}
          </div>

          <div className="rounded-3xl border border-zinc-200 p-6 dark:border-zinc-800">
            <h3 className="text-xl font-semibold">What you could improve</h3>

            {data.improvements.length > 0 ? (
              <ul className="mt-4 space-y-3 text-zinc-600 dark:text-zinc-300">
                {data.improvements.map((improvement, index) => (
                  <li key={index}>• {improvement}</li>
                ))}
              </ul>
            ) : (
              <p className="mt-4 text-zinc-500">
                No major improvements were detected.
              </p>
            )}
          </div>
        </>
      )}

      {/* ================================================= */}
      {/* ACTIONS */}
      {/* ================================================= */}

      <div className="flex flex-wrap gap-3">
        <button
          onClick={onAnalyzeAnother}
          className="rounded-full bg-zinc-950 px-6 py-3 text-sm font-medium text-white transition hover:bg-zinc-800 dark:bg-white dark:text-zinc-950 dark:hover:bg-zinc-200"
        >
          Analyze Another Photo
        </button>

        <button
          type="button"
          onClick={() => setShowAskShashin((current) => !current)}
          className="rounded-full border border-zinc-200 px-6 py-3 text-sm font-medium transition hover:bg-zinc-100 dark:border-zinc-700 dark:hover:bg-zinc-800"
        >
          {showAskShashin ? "Close SHASHIN" : "Ask SHASHIN"}
        </button>
      </div>
      {/* ================================================= */}
      {/* ASK SHASHIN */}
      {/* ================================================= */}

      {showAskShashin && (
        <div className="rounded-3xl border border-zinc-200 bg-zinc-50 p-6 dark:border-zinc-800 dark:bg-zinc-900">
          <p className="text-sm font-medium text-zinc-500">ASK SHASHIN</p>

          <h3 className="mt-2 text-2xl font-semibold">
            Ask me about this photograph.
          </h3>

          <p className="mt-2 max-w-2xl text-zinc-500 dark:text-zinc-400">
            Ask anything about this photo, your camera settings, or how you can
            improve.
          </p>

          {/* SUGGESTED QUESTIONS */}

          <div className="mt-5 flex flex-wrap gap-2">
            {suggestedQuestions.map((suggestion) => (
              <button
                key={suggestion}
                type="button"
                onClick={() => {
                  setQuestion(suggestion);
                  setAnswer("");
                  setAskError("");
                }}
                className="rounded-full border border-zinc-200 bg-white px-4 py-2 text-sm transition hover:bg-zinc-100 dark:border-zinc-700 dark:bg-zinc-950 dark:hover:bg-zinc-800"
              >
                {suggestion}
              </button>
            ))}
          </div>

          {/* ANSWER */}

          {answer && (
            <div className="mt-6 rounded-2xl border border-zinc-200 bg-white p-5 dark:border-zinc-800 dark:bg-zinc-950">
              <p className="text-xs font-medium uppercase tracking-wider text-zinc-500">
                SHASHIN
              </p>

              <p className="mt-3 leading-7 text-zinc-700 dark:text-zinc-200">
                {answer}
              </p>
            </div>
          )}

          {/* ERROR */}

          {askError && (
            <p role="alert" className="mt-4 text-sm text-red-600 dark:text-red-400">
              {askError}
            </p>
          )}

          {/* INPUT */}

          <div className="mt-6 flex flex-col gap-3 sm:flex-row">
            <input
              type="text"
              value={question}
              onChange={(event) => {
                setQuestion(event.target.value);
                setAskError("");
              }}
              onKeyDown={(event) => {
                if (event.key === "Enter") {
                  event.preventDefault();
                  void handleAskShashin();
                }
              }}
              placeholder="Ask something about this photograph..."
              className="min-w-0 flex-1 rounded-full border border-zinc-200 bg-white px-5 py-3 text-sm outline-none transition focus:border-zinc-400 dark:border-zinc-700 dark:bg-zinc-950 dark:focus:border-zinc-500"
            />

            <button
              type="button"
              onClick={() => void handleAskShashin()}
              disabled={!question.trim() || isAsking}
              className="rounded-full bg-zinc-950 px-6 py-3 text-sm font-medium text-white transition hover:bg-zinc-800 disabled:cursor-not-allowed disabled:opacity-50 dark:bg-white dark:text-zinc-950 dark:hover:bg-zinc-200"
            >
              {isAsking ? "Thinking..." : "Ask"}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
