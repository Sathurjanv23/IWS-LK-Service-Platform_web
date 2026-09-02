"""
Content-Based Job Recommendation Engine for IWS.LK Workers.

Algorithm: Weighted TF-IDF + Cosine Similarity
─────────────────────────────────────────────────────────────────────────────
Honestly documented — this is NOT a supervised ML model. There are no labels,
no training split, and no accuracy metrics to report. This is a content-based
ranking system that scores task relevance for a given worker profile.

Input features used:
  Worker side:
    - skills (list of strings)
    - preferred_categories (list of strings)
    - district / town
    - completed task history (categories of previously completed jobs)

  Task side:
    - title
    - description
    - category
    - district / town
    - budget (normalised)

Scoring:
  1. TF-IDF cosine similarity between worker skill corpus and task text corpus.
  2. Category match bonus (+0.3 if task category in worker preferred categories).
  3. District match bonus (+0.2 if same district).
  4. Budget preference bonus (optional — if worker has average completed budget).
  5. Cold-start fallback: if no history/skills, return recently posted OPEN tasks.

Match explanation is generated from whichever signals contributed positively.

Limitations (documented):
  - No collaborative filtering (requires user-interaction matrix that doesn't exist yet).
  - Similarity score is relative, not calibrated accuracy.
  - Cold-start fallback is a sorted list with no personalisation.
"""

import logging
import re
from typing import List, Dict, Any

logger = logging.getLogger(__name__)

# Optional imports — gracefully degraded if not installed
try:
    import numpy as np
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.metrics.pairwise import cosine_similarity
    ML_AVAILABLE = True
except ImportError:
    ML_AVAILABLE = False
    logger.warning("scikit-learn/numpy not available — recommendation engine disabled, using fallback.")


# ── Text preprocessing ────────────────────────────────────────────────────────
def _clean(text: str) -> str:
    text = str(text).lower()
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _worker_corpus(worker: dict) -> str:
    """Build a single text string representing the worker's expertise."""
    parts = []
    parts.extend(worker.get("skills", []))
    parts.extend(worker.get("preferred_categories", []))

    bio = worker.get("bio", "")
    if bio:
        parts.append(bio)

    experience = worker.get("experience", "")
    if experience:
        parts.append(experience)

    # Add completed job categories from passed-in history
    for cat in worker.get("_completed_categories", []):
        parts.append(cat)
        parts.append(cat)  # weight it twice

    return _clean(" ".join(parts))


def _task_corpus(task: dict) -> str:
    """Build a single text string representing the task."""
    parts = [
        task.get("title", ""),
        task.get("description", ""),
        task.get("category", ""),
        task.get("district", ""),
        task.get("town", ""),
    ]
    return _clean(" ".join(parts))


# ── Explanation builder ───────────────────────────────────────────────────────
def _build_explanation(task: dict, worker: dict, cosine_score: float) -> str:
    reasons = []

    worker_skills = [s.lower() for s in worker.get("skills", [])]
    task_text = _task_corpus(task).lower()
    matched_skills = [s for s in worker_skills if s in task_text]
    if matched_skills:
        reasons.append(f"Skill match ({', '.join(matched_skills[:3])})")

    if task.get("category", "").lower() in [c.lower() for c in worker.get("preferred_categories", [])]:
        reasons.append("Preferred category")

    if task.get("district", "").lower() == worker.get("district", "").lower() and task.get("district"):
        reasons.append("Same district")

    if not reasons:
        if cosine_score > 0.05:
            reasons.append("Profile keyword match")
        else:
            reasons.append("Recently posted in your area")

    return " + ".join(reasons)


# ── Main recommendation function ──────────────────────────────────────────────
def get_recommendations(
    worker: dict,
    open_tasks: List[dict],
    completed_categories: List[str],
    top_n: int = 20,
) -> List[Dict[str, Any]]:
    """
    Score and rank open tasks for a worker.

    Returns a list of dicts with keys:
      - task (serialized task dict)
      - match_percent (0–100)
      - explanation (human-readable string)

    Cold-start: if the worker has no skills/preferences, returns the top_n
    most recently posted tasks with match_percent based on recency alone.
    """
    if not open_tasks:
        return []

    # Attach completed categories to worker dict for corpus building
    worker = {**worker, "_completed_categories": completed_categories}

    worker_text = _worker_corpus(worker)
    is_cold_start = len(worker_text.strip()) < 10

    if is_cold_start or not ML_AVAILABLE:
        # Cold-start fallback: sorted by recency, no personalisation
        results = []
        for i, task in enumerate(open_tasks[:top_n]):
            match_pct = max(5, 40 - i * 2)  # Decreasing score for newer tasks
            results.append({
                "task": task,
                "match_percent": match_pct,
                "explanation": "Recently posted — complete your profile for personalised recommendations",
            })
        return results

    # ── TF-IDF scoring ────────────────────────────────────────────────────────
    task_texts = [_task_corpus(t) for t in open_tasks]
    corpus = [worker_text] + task_texts

    try:
        vectorizer = TfidfVectorizer(
            ngram_range=(1, 2),
            max_features=5000,
            stop_words="english",
            min_df=1,
        )
        tfidf_matrix = vectorizer.fit_transform(corpus)
        worker_vec = tfidf_matrix[0:1]
        task_vecs = tfidf_matrix[1:]
        cosine_scores = cosine_similarity(worker_vec, task_vecs)[0]
    except Exception as exc:
        logger.error("TF-IDF scoring failed: %s", exc)
        cosine_scores = [0.0] * len(open_tasks)

    # ── Weighted composite score ───────────────────────────────────────────────
    scored = []
    worker_district = worker.get("district", "").lower()
    worker_pref_cats = [c.lower() for c in worker.get("preferred_categories", [])]

    for i, task in enumerate(open_tasks):
        base = float(cosine_scores[i])
        bonus = 0.0

        # Category match bonus
        if task.get("category", "").lower() in worker_pref_cats:
            bonus += 0.3

        # District match bonus
        if task.get("district", "").lower() == worker_district and worker_district:
            bonus += 0.2

        # History match bonus (category already completed)
        if task.get("category", "").lower() in [c.lower() for c in completed_categories]:
            bonus += 0.15

        composite = base + bonus
        scored.append((composite, base, task))

    # Sort by composite score descending
    scored.sort(key=lambda x: x[0], reverse=True)

    # Normalise to 0–100 percent
    max_score = scored[0][0] if scored else 1.0
    if max_score == 0:
        max_score = 1.0

    results = []
    for composite, base_score, task in scored[:top_n]:
        raw_pct = (composite / max_score) * 100
        # Scale: genuine match should be >40%, cold scores capped at 30%
        if base_score < 0.02 and composite < 0.35:
            match_pct = max(5, int(raw_pct * 0.4))
        else:
            match_pct = max(10, min(98, int(raw_pct * 0.9)))

        results.append({
            "task": task,
            "match_percent": match_pct,
            "explanation": _build_explanation(task, worker, base_score),
        })

    return results
