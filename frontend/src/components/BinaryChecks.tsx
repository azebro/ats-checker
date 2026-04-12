import type { BinaryCheck, SeverityLevel } from "@/lib/types";

interface BinaryChecksProps {
  checks: BinaryCheck[];
}

function severityTone(severity: SeverityLevel): string {
  if (severity === "critical") {
    return "border-rose-200 bg-rose-50 text-rose-700";
  }
  if (severity === "warning") {
    return "border-amber-200 bg-amber-50 text-amber-700";
  }
  return "border-sky-200 bg-sky-50 text-sky-700";
}

function splitChecks(checks: BinaryCheck[]) {
  return {
    passing: checks.filter((check) => check.passed),
    failing: checks.filter((check) => !check.passed)
  };
}

export function BinaryChecks({ checks }: BinaryChecksProps) {
  const { passing, failing } = splitChecks(checks);
  const groups = [
    { title: `Needs attention (${failing.length})`, items: failing },
    { title: `Passing checks (${passing.length})`, items: passing }
  ];

  return (
    <section className="panel p-6 sm:p-8" aria-labelledby="binary-checks-title">
      <div className="mb-6">
        <p className="eyebrow">Pass / Fail Checks</p>
        <h2 id="binary-checks-title" className="mt-4 text-3xl font-semibold text-slate-950">
          Binary compliance checks
        </h2>
      </div>

      <div className="grid gap-5 lg:grid-cols-2">
        {groups.map((group) => (
          <div key={group.title} className="space-y-3 rounded-[24px] border border-slate-200 bg-white/65 p-4">
            <h3 className="text-lg font-semibold text-slate-900">{group.title}</h3>
            {group.items.length === 0 ? (
              <p className="text-sm text-slate-500">No items in this group.</p>
            ) : (
              <ul className="space-y-3">
                {group.items.map((check) => (
                  <li key={`${group.title}-${check.name}`} className={`rounded-2xl border p-4 ${severityTone(check.severity)}`}>
                    <div className="flex items-start gap-3">
                      <span className="mt-0.5 text-lg font-semibold">{check.passed ? "✓" : "✗"}</span>
                      <div>
                        <p className="text-sm font-semibold">{check.name}</p>
                        <p className="mt-1 text-sm leading-6">{check.message}</p>
                      </div>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </div>
        ))}
      </div>
    </section>
  );
}