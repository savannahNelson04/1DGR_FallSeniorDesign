"""
Candidate -> Company matching (our part). One file, separate from the Job <-> Candidate
algorithm in matching-algorithm/matching, which this file only reads from and never changes.

Steps, as in the Candidate -> Company diagram:
  1. Pick a candidate.
  2. Must pass: the same candidate check the Job <-> Candidate engine uses
     (open to work, work authorization, FCRA consent, job search status).
  3. Weighted match score: for every open role the candidate is eligible for, the engine's
     category scores are blended with the weights below. A company's score is its best role.
  4. Highest score first. If scores tie, the newest company is on top. Companies with no
     eligible open role are listed last, newest first.

Scores are used to rank only and are never returned to the screen.

If the Job <-> Candidate team renames or adds a scored category, nothing here breaks:
categories that are not in WEIGHTS are ignored, and the remaining weights are re-balanced.
"""
from __future__ import annotations

from typing import Callable

# Draft weights from the diagram (whole-number percents, must total 100).
# The key is the engine's category name; the label is how the diagram / Admin page names it.
WEIGHTS = {"trajectory": 40, "logistics": 25, "culture": 20, "skills": 15}
LABELS = {
    "trajectory": "Industry & Role Fit",   # industry interests, target role, seniority
    "logistics": "Logistics",              # location / relocation, work type
    "culture": "Values & Culture",         # core values, bio vs mission
    "skills": "Skills",                    # open-role skills vs candidate skills
}


def role_score(categories, weights: dict) -> float:
    """Blend one role's category scores (0-100 each) with the weights.
    A category with no data (score None) is left out and the rest re-balanced."""
    present = [(weights[c.name], c.score) for c in categories
               if c.score is not None and weights.get(c.name)]
    total = sum(w for w, _ in present)
    return round(sum(w * s for w, s in present) / total, 2) if total else 0.0


def rank_companies(engine, data, candidate_id: str, weights: dict,
                   added_key: Callable) -> list:
    """Return [(company_id, best_role_title)] in ranked order. Companies with no eligible
    role have an empty title. `added_key(company)` gives a sortable 'date added' text."""
    best = {}
    for r in engine.ranked_results_for_candidate(candidate_id):   # Step 2 already applied
        job = data.jobs[r.job_id]
        score = role_score(r.categories, weights)
        if job.company_id not in best or score > best[job.company_id][0]:
            best[job.company_id] = (score, job.title)

    ids = list(reversed(list(data.companies)))                    # fallback: later = newer
    ids.sort(key=lambda u: added_key(data.companies[u]), reverse=True)        # newest first
    ids.sort(key=lambda u: -(best[u][0] if u in best else -1))    # stable: ties stay newest first
    return [(u, best[u][1] if u in best else "") for u in ids]
