"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { BinaryChecks } from "@/components/BinaryChecks";
import { DimensionBreakdown } from "@/components/DimensionBreakdown";
import { Footer } from "@/components/Footer";
import { GapAnalysis } from "@/components/GapAnalysis";
import { Recommendations } from "@/components/Recommendations";
import { ScoreGauge } from "@/components/ScoreGauge";
import { deleteUserData, exportUserData } from "@/lib/api";
import { useValidation } from "@/hooks/useValidation";

interface ResultsPageProps {
  params: {
    jobId: string;
  };
}

function LoadingSkeleton() {
  return (
    <section className="panel space-y-6 p-6 sm:p-8" aria-live="polite">
      <div className="space-y-3">
        <div className="h-4 w-32 animate-pulse rounded-full bg-slate-200" />
        <div className="h-10 w-3/4 animate-pulse rounded-full bg-slate-200" />
        <div className="h-5 w-2/3 animate-pulse rounded-full bg-slate-200" />
      </div>
      <div className="grid gap-4 lg:grid-cols-[0.9fr_1.1fr]">
        <div className="h-72 animate-pulse rounded-[28px] bg-slate-200" />
        <div className="grid gap-4 sm:grid-cols-2">
          <div className="h-32 animate-pulse rounded-[24px] bg-slate-200" />
          <div className="h-32 animate-pulse rounded-[24px] bg-slate-200" />
          <div className="h-32 animate-pulse rounded-[24px] bg-slate-200" />
          <div className="h-32 animate-pulse rounded-[24px] bg-slate-200" />
        </div>
      </div>
      <p className="text-sm leading-6 text-slate-600">
        Processing is underway. This page polls the backend until the job is completed or fails.
      </p>
    </section>
  );
}

export default function ResultsPage({ params }: ResultsPageProps) {
  const router = useRouter();
  const { job, state, error, refresh } = useValidation(params.jobId);
  const [actionState, setActionState] = useState<"idle" | "exporting" | "deleting">("idle");
  const [actionError, setActionError] = useState<string | null>(null);

  const result = job?.result;
  const isFailed =
    state === "failed" ||
    job?.status === "failed" ||
    job?.status === "expired" ||
    job?.status === "deleted" ||
    job?.status === "dead_lettered";
  const isLoading = !isFailed && (state === "processing" || state === "idle" || !job);

  async function handleExport() {
    setActionState("exporting");
    setActionError(null);

    try {
      const exportPayload = await exportUserData(params.jobId);
      const blob = new Blob([JSON.stringify(exportPayload, null, 2)], {
        type: "application/json"
      });
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `ats-checker-${params.jobId}.json`;
      link.click();
      URL.revokeObjectURL(url);
    } catch (caughtError) {
      setActionError(
        caughtError instanceof Error ? caughtError.message : "Export could not be completed."
      );
    } finally {
      setActionState("idle");
    }
  }

  async function handleDelete() {
    if (!window.confirm("Delete this validation job and its retained data?")) {
      return;
    }

    setActionState("deleting");
    setActionError(null);

    try {
      await deleteUserData(params.jobId);
      router.push("/");
    } catch (caughtError) {
      setActionError(
        caughtError instanceof Error ? caughtError.message : "Delete request failed."
      );
    } finally {
      setActionState("idle");
    }
  }

  return (
    <main className="space-y-8 pb-10 sm:space-y-10">
      <section className="panel px-6 py-6 sm:px-8">
        <div className="flex flex-col gap-5 lg:flex-row lg:items-end lg:justify-between">
          <div>
            <p className="eyebrow">Validation Result</p>
            <h1 className="mt-4 text-4xl font-semibold text-slate-950 sm:text-5xl">CV assessment report</h1>
            <p className="mt-3 max-w-3xl text-base leading-7 text-slate-600">
              Review the overall score, detailed checks, and targeted fixes. If a job description was
              supplied, this page also shows keyword and skills alignment gaps.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <Link className="rounded-full border border-slate-300 px-4 py-3 text-sm font-semibold text-slate-700 transition hover:border-slate-400 hover:text-slate-950" href="/">
              Upload Another
            </Link>
            <button
              className="rounded-full border border-slate-300 px-4 py-3 text-sm font-semibold text-slate-700 transition hover:border-slate-400 hover:text-slate-950 disabled:cursor-not-allowed disabled:opacity-60"
              disabled={actionState !== "idle"}
              onClick={() => {
                void handleExport();
              }}
              type="button"
            >
              {actionState === "exporting" ? "Exporting..." : "Export My Data"}
            </button>
            <button
              className="rounded-full border border-rose-300 px-4 py-3 text-sm font-semibold text-rose-700 transition hover:border-rose-400 hover:text-rose-900 disabled:cursor-not-allowed disabled:opacity-60"
              disabled={actionState !== "idle"}
              onClick={() => {
                void handleDelete();
              }}
              type="button"
            >
              {actionState === "deleting" ? "Deleting..." : "Delete My Data"}
            </button>
          </div>
        </div>

        {job ? (
          <div className="mt-6 flex flex-wrap gap-3">
            <span className="rounded-full bg-slate-950 px-3 py-1 text-xs font-semibold uppercase tracking-[0.2em] text-white">
              {job.result ? (job.result.mode === "full_score" ? "Full Score" : "Standalone") : job.status}
            </span>
            <span className="rounded-full bg-white px-3 py-1 text-xs font-semibold uppercase tracking-[0.2em] text-slate-700 ring-1 ring-slate-200">
              {job.market_profile.name}
            </span>
            <span className="rounded-full bg-white px-3 py-1 text-xs font-semibold uppercase tracking-[0.2em] text-slate-700 ring-1 ring-slate-200">
              {job.status}
            </span>
          </div>
        ) : null}
      </section>

      {actionError ? (
        <section className="rounded-[24px] border border-rose-200 bg-rose-50 px-5 py-4 text-sm text-rose-700">
          {actionError}
        </section>
      ) : null}

      {isLoading ? <LoadingSkeleton /> : null}

      {isFailed ? (
        <section className="panel p-6 sm:p-8">
          <p className="eyebrow">Processing Failed</p>
          <h2 className="mt-4 text-3xl font-semibold text-slate-950">The backend did not complete this validation job.</h2>
          <p className="mt-3 text-base leading-7 text-slate-600">
            {job?.error?.message ?? error ?? "The job failed before a score report was returned."}
          </p>
          <button
            className="mt-6 rounded-full bg-slate-950 px-5 py-3 text-sm font-semibold text-white transition hover:bg-slate-800"
            onClick={() => {
              void refresh();
            }}
            type="button"
          >
            Retry Polling
          </button>
        </section>
      ) : null}

      {result ? (
        <>
          <ScoreGauge
            interpretationBand={result.interpretation_band}
            score={result.total_score}
          />
          <DimensionBreakdown dimensions={result.dimensions} />
          <BinaryChecks checks={result.binary_checks} />
          {result.mode === "full_score" ? (
            <GapAnalysis
              items={result.gap_analysis}
              keywordAlignment={result.dimensions.keyword_alignment}
            />
          ) : null}
          <Recommendations recommendations={result.recommendations} />
        </>
      ) : null}

      <Footer />
    </main>
  );
}
