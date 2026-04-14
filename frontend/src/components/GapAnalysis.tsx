import type { DimensionScore, GapItem } from "@/lib/types";

interface GapAnalysisProps {
  items: GapItem[];
  keywordAlignment?: DimensionScore;
}

interface MatchedSkillCard {
  skill: string;
  matchType: string;
  confidence: string;
  placement: string;
}

function parseMatchedSkills(keywordAlignment?: DimensionScore): MatchedSkillCard[] {
  if (!keywordAlignment) {
    return [];
  }

  return keywordAlignment.sub_scores
    .filter((subScore) => subScore.name.startsWith("skill_"))
    .map((subScore) => {
      const details = subScore.details ?? "";
      const match = details.match(/^(exact|synonym|fuzzy|semantic) match \((\d+)%\), placement: (.*?), effective weight:/i);

      return {
        skill: subScore.name.replace(/^skill_/, "").replaceAll("_", " "),
        matchType: match?.[1]?.toLowerCase() ?? "unknown",
        confidence: match?.[2] ?? `${subScore.score}`,
        placement: match?.[3] ?? "unknown"
      };
    })
    .filter((item) => item.matchType === "exact" || item.matchType === "synonym");
}

function missingTone(gapType: string): string {
  if (gapType === "missing_required") {
    return "border-rose-200 bg-rose-50 text-rose-800";
  }
  if (gapType === "missing_preferred") {
    return "border-slate-200 bg-slate-50 text-slate-700";
  }
  return "border-amber-200 bg-amber-50 text-amber-800";
}

function gapLabel(gapType: string): string {
  switch (gapType) {
    case "missing_required":
      return "Missing required";
    case "missing_preferred":
      return "Missing preferred";
    case "partial_match":
      return "Partial match";
    case "semantic_only":
      return "Semantic match";
    default:
      return gapType.replaceAll("_", " ");
  }
}

export function GapAnalysis({ items, keywordAlignment }: GapAnalysisProps) {
  const matchedSkills = parseMatchedSkills(keywordAlignment);

  return (
    <section className="panel p-6 sm:p-8" aria-labelledby="gap-analysis-title">
      <div className="mb-6">
        <p className="eyebrow">JD Alignment</p>
        <h2 id="gap-analysis-title" className="mt-4 text-3xl font-semibold text-slate-950">
          Skill gap analysis
        </h2>
      </div>

      <div className="grid gap-6 xl:grid-cols-[0.9fr_1.1fr]">
        <div className="space-y-3 rounded-[24px] border border-emerald-200 bg-emerald-50 p-5 text-emerald-900">
          <h3 className="text-lg font-semibold">Matched skills</h3>
          {matchedSkills.length === 0 ? (
            <p className="text-sm leading-6 text-emerald-900/80">
              No exact or synonym matches were exposed in the current scoring output.
            </p>
          ) : (
            <ul className="space-y-3">
              {matchedSkills.map((match) => (
                <li key={`${match.skill}-${match.matchType}`} className="rounded-2xl border border-emerald-200 bg-white/70 p-4">
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <p className="text-sm font-semibold">{match.skill}</p>
                      <p className="mt-1 text-xs uppercase tracking-[0.2em] text-emerald-700">
                        {match.matchType}
                      </p>
                    </div>
                    <span className="rounded-full bg-emerald-600 px-2.5 py-1 text-xs font-semibold uppercase tracking-[0.2em] text-white">
                      {`${match.confidence}%`}
                    </span>
                  </div>
                  <p className="mt-2 text-sm leading-6 text-emerald-900/80">
                    Found in {match.placement}. Keep this phrasing near measurable achievements.
                  </p>
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="space-y-3">
          {items.length === 0 ? (
            <div className="rounded-[24px] border border-slate-200 bg-white/65 p-5">
              <p className="text-sm leading-6 text-slate-600">
                No additional JD gaps were reported for this run.
              </p>
            </div>
          ) : (
            items.map((item) => (
              <article key={`${item.gap_type}-${item.category}-${item.skill}`} className={`rounded-[24px] border p-5 ${missingTone(item.gap_type)}`}>
                <div className="flex flex-wrap items-center gap-3">
                  <span className="rounded-full bg-white/70 px-2.5 py-1 text-xs font-semibold uppercase tracking-[0.2em]">
                    {gapLabel(item.gap_type)}
                  </span>
                  <span className="rounded-full bg-white/70 px-2.5 py-1 text-xs font-semibold uppercase tracking-[0.2em]">
                    {item.category}
                  </span>
                  {item.match_confidence > 0 ? (
                    <span className="rounded-full bg-white/70 px-2.5 py-1 text-xs font-semibold uppercase tracking-[0.2em]">
                      {`${Math.round(item.match_confidence * 100)}% confidence`}
                    </span>
                  ) : null}
                </div>
                <h3 className="mt-4 text-lg font-semibold">{item.skill}</h3>
                <p className="mt-2 text-sm leading-6">{item.suggestion}</p>
              </article>
            ))
          )}
        </div>
      </div>
    </section>
  );
}