# Future Features

Ideas and feature concepts beyond the current Phase 0–4 roadmap. Items here are exploratory and not yet committed to a sprint.

---

## F1 — Iterative CV-to-JD Alignment Coach

**Priority:** High
**Depends on:** Phase 1 scoring, Phase 2 semantic matching, Phase 4 LLM explanation generation

### Problem

Users receive a score report showing which keywords are missing and which sections are weak, but they must figure out *how* to fix their CV themselves. The gap between "you're missing X" and "here's how to add X convincingly" is where most candidates get stuck.

### Proposed Behaviour

When a user uploads both a CV and a job description, the system enters a guided alignment mode:

1. **Initial analysis** — run the full scoring pipeline (parseability, section completeness, keyword alignment, consistency) and produce the standard report.
2. **Targeted suggestions** — for each gap or low-scoring dimension, generate concrete rewrite suggestions using the LLM. Suggestions respect the candidate's actual experience rather than fabricating content.
3. **User applies changes** — the candidate edits their CV offline and re-uploads.
4. **Delta report** — the system compares the new score against the previous attempt, highlights what improved and what regressed, and offers a fresh round of suggestions.
5. **Repeat** — the loop continues until the candidate is satisfied or the score plateaus.

### Key Design Considerations

- **Honesty constraint** — suggestions must draw on content already present in the CV (reframing, reordering, keyword injection) rather than inventing experience the candidate does not have. This is critical for EU AI Act compliance and user trust.
- **Session continuity** — the system needs to track iteration history within a session so delta reports are meaningful. This requires extending the current ephemeral `JobManager` with a lightweight session concept or persisting iteration chains in Azure SQL.
- **Suggestion granularity** — offer section-level and bullet-level rewrites, not whole-CV regeneration. Candidates want surgical fixes, not a ghostwritten document.
- **Market awareness** — suggestions should respect the selected market profile (UK heading conventions, DACH formality expectations, Europass structure constraints).
- **Cost control** — each iteration round-trips through the LLM. Implement a per-session iteration cap (e.g., 5 rounds) and show estimated token usage.

### User Flow (Frontend)

```text
Upload CV + JD
    ↓
Score Report + Gap Analysis
    ↓
"Improve my CV" button
    ↓
Section-by-section suggestions (expandable cards)
    ↓
User edits CV, re-uploads
    ↓
Delta Report: "+8 points, keyword alignment improved, still missing X"
    ↓
Next round of suggestions (or "looks good" if score is high)
```

### API Surface (Sketch)

```
POST /api/v1/cv/align
  Body: file (CV), jd_text, session_id? (optional, for iterations)
  Returns: AlignmentReport {
    score_report: ScoreReport,
    suggestions: Suggestion[],
    session_id: string,
    iteration: int,
    delta: DeltaReport? (null on first iteration)
  }

GET /api/v1/cv/align/{session_id}/history
  Returns: iteration history with scores and suggestion acceptance rates
```

### Technical Dependencies

- LLM structured output for generating per-section suggestions
- Session storage (extend `JobManager` or use Azure SQL)
- Delta scoring (compare two `ScoreReport` instances dimension by dimension)
- Frontend: multi-step wizard component with diff visualisation

### Open Questions

- Should suggestions be presented as plain text or as tracked-changes-style diffs?
- How do we handle candidates who upload a fundamentally different CV between iterations (detect and warn)?
- Should the system auto-apply low-risk suggestions (e.g., keyword synonyms) with a preview, or always require manual editing?
- Rate-limiting: per-session cap vs per-user daily cap?
