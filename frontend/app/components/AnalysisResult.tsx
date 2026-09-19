import type { AnalysisResultData } from "../types/analysis";

type AnalysisResultProps = {
  data: AnalysisResultData;
  onAnalyzeAnother: () => void;
};

export default function AnalysisResult({
  data,
  onAnalyzeAnother,
}: AnalysisResultProps) {
  return (
    <div className="space-y-8">

      {/* ================================================= */}
      {/* HEADER */}
      {/* ================================================= */}

      <div>
        <p className="text-sm font-medium text-zinc-500">
          SHASHIN ANALYSIS
        </p>

        <h2 className="mt-2 text-3xl font-semibold tracking-tight">
          Here is what I see in your photo.
        </h2>

        <p className="mt-2 text-zinc-500 dark:text-zinc-400">
          SHASHIN is learning how to understand your photograph.
        </p>
      </div>

      {/* ================================================= */}
      {/* OVERALL SCORE */}
      {/* ================================================= */}

      <div className="rounded-3xl border border-zinc-200 bg-zinc-50 p-8 dark:border-zinc-800 dark:bg-zinc-900">
        <p className="text-sm text-zinc-500">
          Overall Score
        </p>

        <div className="mt-3 flex items-end gap-3">
          <span className="text-6xl font-semibold">
            {data.overallScore}
          </span>

          <span className="mb-2 text-zinc-500">
            / 100
          </span>
        </div>

        <p className="mt-4 text-zinc-600 dark:text-zinc-300">
          A strong photograph with good focus and a solid composition.
        </p>
      </div>

      {/* ================================================= */}
      {/* SCORES */}
      {/* ================================================= */}

      <div>
        <h3 className="text-xl font-semibold">
          Technical & Composition
        </h3>

        <div className="mt-4 grid gap-4 sm:grid-cols-2">
          {data.scores.map((item) => (
            <div
              key={item.name}
              className="rounded-2xl border border-zinc-200 p-5 dark:border-zinc-800"
            >
              <div className="flex items-center justify-between">
                <span className="font-medium">
                  {item.name}
                </span>

                <span className="font-semibold">
                  {item.score}
                </span>
              </div>

              <div className="mt-3 h-2 overflow-hidden rounded-full bg-zinc-200 dark:bg-zinc-800">
                <div
                  className="h-full rounded-full bg-zinc-900 dark:bg-white"
                  style={{
                    width: `${Math.max(
                      0,
                      Math.min(100, item.score),
                    )}%`,
                  }}
                />
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* ================================================= */}
      {/* STRENGTHS */}
      {/* ================================================= */}

      <div className="rounded-3xl border border-zinc-200 p-6 dark:border-zinc-800">
        <h3 className="text-xl font-semibold">
          What you did well
        </h3>

        {data.strengths.length > 0 ? (
          <ul className="mt-4 space-y-3 text-zinc-600 dark:text-zinc-300">
            {data.strengths.map((strength, index) => (
              <li key={index}>
                • {strength}
              </li>
            ))}
          </ul>
        ) : (
          <p className="mt-4 text-zinc-500">
            No specific strengths were detected.
          </p>
        )}
      </div>

      {/* ================================================= */}
      {/* IMPROVEMENTS */}
      {/* ================================================= */}

      <div className="rounded-3xl border border-zinc-200 p-6 dark:border-zinc-800">
        <h3 className="text-xl font-semibold">
          What you could improve
        </h3>

        {data.improvements.length > 0 ? (
          <ul className="mt-4 space-y-3 text-zinc-600 dark:text-zinc-300">
            {data.improvements.map((improvement, index) => (
              <li key={index}>
                • {improvement}
              </li>
            ))}
          </ul>
        ) : (
          <p className="mt-4 text-zinc-500">
            No major improvements were detected.
          </p>
        )}
      </div>

      {/* ================================================= */}
      {/* WHY IT MATTERS */}
      {/* ================================================= */}

      <div className="rounded-3xl border border-zinc-200 bg-zinc-50 p-6 dark:border-zinc-800 dark:bg-zinc-900">
        <p className="text-sm font-medium text-zinc-500">
          WHY THIS MATTERS
        </p>

        <h3 className="mt-2 text-xl font-semibold">
          {data.whyItMatters.title}
        </h3>

        <p className="mt-3 leading-7 text-zinc-600 dark:text-zinc-300">
          {data.whyItMatters.explanation}
        </p>
      </div>

      {/* ================================================= */}
      {/* PRACTICE */}
      {/* ================================================= */}

      <div className="rounded-3xl border border-zinc-200 p-6 dark:border-zinc-800">
        <p className="text-sm font-medium text-zinc-500">
          YOUR NEXT PRACTICE
        </p>

        <h3 className="mt-2 text-xl font-semibold">
          {data.practiceChallenge.title}
        </h3>

        <p className="mt-3 text-zinc-600 dark:text-zinc-300">
          {data.practiceChallenge.description}
        </p>
      </div>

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
          className="rounded-full border border-zinc-200 px-6 py-3 text-sm font-medium transition hover:bg-zinc-100 dark:border-zinc-700 dark:hover:bg-zinc-800"
        >
          Ask SHASHIN
        </button>
      </div>
    </div>
  );
}