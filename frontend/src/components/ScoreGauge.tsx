import type { ScoreReport } from "@/lib/types";

interface ScoreGaugeProps {
  score: number;
  interpretationBand: ScoreReport["interpretation_band"];
}

function gaugeColor(score: number): string {
  if (score >= 75) {
    return "#15803d";
  }
  if (score >= 50) {
    return "#d97706";
  }
  return "#dc2626";
}

export function ScoreGauge({ score, interpretationBand }: ScoreGaugeProps) {
  const normalizedScore = Math.max(0, Math.min(100, score));
  const radius = 76;
  const circumference = 2 * Math.PI * radius;
  const offset = circumference - (normalizedScore / 100) * circumference;
  const stroke = gaugeColor(normalizedScore);

  return (
    <section className="panel p-6 sm:p-8" aria-labelledby="score-gauge-title">
      <div className="flex flex-col items-center gap-6 sm:flex-row sm:items-center sm:justify-between">
        <div className="space-y-3">
          <p className="eyebrow">Total Score</p>
          <h2 id="score-gauge-title" className="text-3xl font-semibold text-slate-950 sm:text-4xl">
            Overall ATS readiness
          </h2>
          <p className="max-w-md text-sm leading-6 text-slate-600 sm:text-base">
            The overall score combines structure, section coverage, job-targeting signal, and
            consistency checks.
          </p>
        </div>

        <div className="relative grid h-56 w-56 place-items-center">
          <svg className="h-56 w-56 -rotate-90" viewBox="0 0 192 192" aria-hidden="true">
            <circle cx="96" cy="96" fill="none" r={radius} stroke="rgba(148, 163, 184, 0.22)" strokeWidth="16" />
            <circle
              cx="96"
              cy="96"
              fill="none"
              r={radius}
              stroke={stroke}
              strokeDasharray={circumference}
              strokeDashoffset={offset}
              strokeLinecap="round"
              strokeWidth="16"
            />
          </svg>
          <div className="absolute inset-7 grid place-items-center rounded-full border border-white/80 bg-white/80 text-center shadow-insetRing backdrop-blur">
            <div>
              <p className="text-5xl font-semibold text-slate-950">{normalizedScore}</p>
              <p className="mt-1 text-xs font-semibold uppercase tracking-[0.26em] text-slate-500">
                out of 100
              </p>
            </div>
          </div>
        </div>
      </div>

      <div className="mt-6 rounded-[22px] border border-slate-200 bg-slate-50/80 px-5 py-4">
        <p className="text-xs font-semibold uppercase tracking-[0.24em] text-slate-500">Interpretation</p>
        <p className="mt-2 text-xl font-semibold text-slate-900">{interpretationBand}</p>
      </div>
    </section>
  );
}