import Link from "next/link";

export default function Navbar() {
  return (
    <nav className="border-b border-zinc-200 bg-white/80 px-6 py-4 backdrop-blur dark:border-zinc-800 dark:bg-zinc-950/80">
      <div className="mx-auto flex max-w-7xl items-center justify-between">

        {/* SHASHIN Logo */}
        <Link href="/">
          <div>
            <h1 className="text-2xl font-semibold tracking-tight">
              SHASHIN
            </h1>

            <p className="text-xs text-zinc-500 dark:text-zinc-400">
              See. Shoot. Learn. Improve.
            </p>
          </div>
        </Link>

        {/* Navigation */}
        <div className="hidden gap-6 text-sm text-zinc-600 md:flex dark:text-zinc-300">

          <Link
            href="/"
            className="font-medium text-zinc-950 dark:text-white"
          >
            Home
          </Link>

          <Link
            href="/analyze"
            className="hover:text-zinc-950 dark:hover:text-white"
          >
            Analyze
          </Link>

          <Link
            href="/learn"
            className="hover:text-zinc-950 dark:hover:text-white"
          >
            Learn
          </Link>

          <Link
            href="/practice"
            className="hover:text-zinc-950 dark:hover:text-white"
          >
            Practice
          </Link>

          <Link
            href="/progress"
            className="hover:text-zinc-950 dark:hover:text-white"
          >
            Progress
          </Link>

        </div>

        {/* AI Coach */}
        <button className="rounded-full border border-zinc-200 px-4 py-2 text-sm transition hover:bg-zinc-100 dark:border-zinc-700 dark:hover:bg-zinc-800">
          AI Coach
        </button>

      </div>
    </nav>
  );
}