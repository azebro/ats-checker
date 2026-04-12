import { DimensionCard } from "@/components/DimensionCard";
import type { DimensionBreakdown as DimensionBreakdownType } from "@/lib/types";

interface DimensionBreakdownProps {
  dimensions: DimensionBreakdownType;
}

export function DimensionBreakdown({ dimensions }: DimensionBreakdownProps) {
  return (
    <section className="panel p-6 sm:p-8" aria-labelledby="dimension-breakdown-title">
      <div className="mb-6">
        <p className="eyebrow">Score Breakdown</p>
        <h2 id="dimension-breakdown-title" className="mt-4 text-3xl font-semibold text-slate-950">
          Dimension details
        </h2>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <DimensionCard dimension={dimensions.parseability} title="Parseability" />
        <DimensionCard dimension={dimensions.section_completeness} title="Section completeness" />
        <DimensionCard dimension={dimensions.keyword_alignment} title="Keyword alignment" />
        <DimensionCard dimension={dimensions.consistency} title="Consistency" />
      </div>
    </section>
  );
}