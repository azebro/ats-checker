"use client";

import { useEffect } from "react";

export default function GlobalError({
  error,
  reset
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  useEffect(() => {
    console.error(error);
  }, [error]);

  return (
    <main className="flex min-h-[70vh] items-center justify-center">
      <section className="panel w-full max-w-2xl p-8 text-center sm:p-10">
        <p className="eyebrow">Application Error</p>
        <h1 className="mt-5 text-4xl font-semibold text-slate-950">The frontend hit an unexpected error.</h1>
        <p className="mx-auto mt-4 max-w-xl text-base leading-7 text-slate-600">
          Try the action again. If the problem persists, refresh the page and check that the API is
          reachable on port 8000.
        </p>
        <button
          className="mt-8 inline-flex items-center justify-center rounded-full bg-slate-950 px-5 py-3 text-sm font-semibold text-white transition hover:bg-slate-800"
          onClick={reset}
          type="button"
        >
          Retry
        </button>
      </section>
    </main>
  );
}