import type { Recommendation, SeverityLevel } from "@/lib/types";

interface RecommendationsProps {
  recommendations: Recommendation[];
}

const SEVERITY_ORDER: Record<SeverityLevel, number> = {
  critical: 0,
  warning: 1,
  info: 2
};

function badgeTone(severity: SeverityLevel): string {
  if (severity === "critical") {
    return "bg-rose-600 text-white";
  }
  if (severity === "warning") {
    return "bg-amber-500 text-slate-950";
  }
  return "bg-sky-100 text-sky-700";
}

function groupRecommendations(recommendations: Recommendation[]) {
  const grouped = new Map<string, Recommendation[]>();

  for (const recommendation of recommendations) {
    const category = recommendation.category || "General";
    const bucket = grouped.get(category) ?? [];
    bucket.push(recommendation);
    grouped.set(category, bucket);
  }

  return [...grouped.entries()].map(([category, items]) => ({
    category,
    items: [...items].sort(
      (left, right) => SEVERITY_ORDER[left.severity] - SEVERITY_ORDER[right.severity]
    )
  }));
}

export function Recommendations({ recommendations }: RecommendationsProps) {
  const groups = groupRecommendations(recommendations);

  return (
    <section className="panel p-6 sm:p-8" aria-labelledby="recommendations-title">
      <div className="mb-6">
        <p className="eyebrow">Prioritized Fixes</p>
        <h2 id="recommendations-title" className="mt-4 text-3xl font-semibold text-slate-950">
          Recommended next actions
        </h2>
      </div>

      <div className="space-y-4">
        {groups.map((group) => (
          <details key={group.category} className="rounded-[24px] border border-slate-200 bg-white/65 p-5" open>
            <summary className="cursor-pointer list-none text-lg font-semibold text-slate-900">
              {group.category}
            </summary>
            <div className="mt-4 grid gap-3">
              {group.items.map((recommendation, index) => (
                <article key={`${group.category}-${index}`} className="rounded-2xl border border-slate-200 bg-white p-4">
                  <div className="flex flex-wrap items-center gap-3">
                    <span className={`rounded-full px-2.5 py-1 text-xs font-semibold uppercase tracking-[0.2em] ${badgeTone(recommendation.severity)}`}>
                      {recommendation.severity}
                    </span>
                  </div>
                  <p className="mt-3 text-base font-semibold text-slate-900">{recommendation.message}</p>
                  <p className="mt-2 text-sm leading-6 text-slate-600">{recommendation.fix_suggestion}</p>
                </article>
              ))}
            </div>
          </details>
        ))}
      </div>
    </section>
  );
}