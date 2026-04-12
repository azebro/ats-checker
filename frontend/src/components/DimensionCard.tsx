import type { DimensionScore } from "@/lib/types";

interface DimensionCardProps {
  title: string;
  dimension: DimensionScore;
}

function progressTone(percentage: number): string {
  if (percentage >= 75) {
    return "bg-emerald-500";
  }
  if (percentage >= 50) {
    return "bg-amber-500";
  }
  return "bg-rose-500";
}

function prettySubScoreName(name: string): string {
  return name
    .replace(/^skill_/, "")
    .replaceAll("_", " ")
    .replace(/\b\w/g, (match) => match.toUpperCase());
}

export function DimensionCard({ title, dimension }: DimensionCardProps) {
  const percentage = dimension.max_score > 0 ? (dimension.score / dimension.max_score) * 100 : 0;

  return (
    <details className="panel-muted overflow-hidden p-5" open>
      <summary className="cursor-pointer list-none">
        <div className="flex items-start justify-between gap-4">
          <div>
            <h3 className="text-lg font-semibold text-slate-950">{title}</h3>
            <p className="mt-1 text-sm text-slate-600">{`${dimension.score} / ${dimension.max_score}`}</p>
          </div>
          <span className="rounded-full bg-slate-950 px-3 py-1 text-xs font-semibold uppercase tracking-[0.2em] text-white">
            {Math.round(percentage)}%
          </span>
        </div>
        <div className="mt-4 h-2.5 overflow-hidden rounded-full bg-slate-200">
          <div className={`h-full rounded-full ${progressTone(percentage)}`} style={{ width: `${Math.max(6, percentage)}%` }} />
        </div>
      </summary>

      {dimension.sub_scores.length > 0 ? (
        <div className="mt-5 space-y-3 border-t border-slate-200 pt-4">
          {dimension.sub_scores.map((subScore) => (
            <div key={`${dimension.name}-${subScore.name}`} className="rounded-2xl border border-slate-200 bg-white/80 p-3">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <p className="text-sm font-semibold text-slate-900">{prettySubScoreName(subScore.name)}</p>
                  {subScore.details ? (
                    <p className="mt-1 text-xs leading-5 text-slate-600">{subScore.details}</p>
                  ) : null}
                </div>
                <p className="text-xs font-semibold uppercase tracking-[0.2em] text-slate-500">
                  {`${subScore.score}/${subScore.max_score}`}
                </p>
              </div>
            </div>
          ))}
        </div>
      ) : null}
    </details>
  );
}