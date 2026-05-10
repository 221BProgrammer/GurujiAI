"""
GuruAI - core/adaptive_engine.py
The intelligence layer that makes learning truly adaptive.
Provides:
  • Mastery score calculation (EMA-based, attempt-weighted)
  • Difficulty adaptation (up/down based on performance trend)
  • Topic readiness detection (prerequisites met?)
  • Learning velocity tracking (how fast is the student improving?)
  • Weak spot identification
  • Spaced repetition scheduling (when to revisit a topic)
  • Performance analytics per topic, unit, and course
  • Personalised study recommendations
  • All functions are pure / stateless — they take data in, return data out
"""

import math
import datetime
from typing import Literal

from core.llm_client import generate_json, generate

DifficultyLevel = Literal["Beginner", "Elementary", "Intermediate", "Advanced", "Expert"]
TopicStatus     = Literal["not_started", "in_progress", "mastered", "needs_review"]

DIFFICULTY_LEVELS: list[DifficultyLevel] = [
    "Beginner", "Elementary", "Intermediate", "Advanced", "Expert"
]

MASTERY_THRESHOLD   = 80    # % — topic is considered mastered
PASS_THRESHOLD      = 60    # % — acceptable performance
FAIL_THRESHOLD      = 40    # % — needs more practice
REVIEW_THRESHOLD    = 70    # % — below this triggers a spaced-repetition review

EMA_ALPHA           = 0.6   # weight given to the newest score
EMA_BETA            = 0.4   # weight given to the running average

SR_INTERVALS        = [1, 3, 7, 14, 30]   # review after 1 day, 3 days, 1 week …



def compute_mastery(
    current_mastery: int,
    new_score: int,
    attempt_number: int = 1,
    time_since_last_days: float = 0,
) -> int:
    """
    Compute the updated mastery score for a topic after a new quiz attempt.

    Uses an Exponential Moving Average (EMA) so that:
    - Recent scores carry more weight than old ones.
    - One bad attempt does not wipe out prior progress.
    - Early attempts have slightly more learning signal (higher alpha).

    Args:
        current_mastery      : Existing mastery % (0–100).
        new_score            : Latest quiz score % (0–100).
        attempt_number       : Which attempt this is (1-indexed).
        time_since_last_days : Days since last attempt (for decay).

    Returns:
        New mastery % (0–100, integer).
    """
    # Apply slight decay for long gaps (forgetting curve)
    decay_factor = _forgetting_decay(time_since_last_days)
    decayed_mastery = max(0, int(current_mastery * decay_factor))

    # For the first attempt, trust the score more
    if attempt_number <= 1:
        alpha = 0.85
        beta  = 0.15
    else:
        alpha = EMA_ALPHA
        beta  = EMA_BETA

    blended = int(decayed_mastery * beta + new_score * alpha)
    return max(0, min(100, blended))


def _forgetting_decay(days: float) -> float:
    """
    Ebbinghaus-inspired forgetting curve decay factor.
    Returns a multiplier between 0.7 and 1.0.

    - 0 days  → 1.00 (no decay)
    - 7 days  → ~0.90
    - 30 days → ~0.80
    - 90 days → ~0.72
    """
    if days <= 0:
        return 1.0
    # Simplified: R = e^(-t/S) where S = stability constant
    stability = 50.0   # days for 50% forgetting
    decay = math.exp(-days / stability)
    # Clamp so we never go below 70% of existing mastery
    return max(0.70, decay)


def bulk_compute_mastery(
    learning_path: list[dict],
    progress_data: dict,
) -> list[dict]:
    """
    Recompute mastery for all topics in the learning path using full attempt history.
    Used on session restore or progress import.

    Args:
        learning_path : List of topic dicts {"unit", "topic", "mastery", "status"}.
        progress_data : Dict of {topic_name: {"attempts": [scores], "mastery": int}}.

    Returns:
        Updated learning_path with recomputed mastery scores.
    """
    updated = []
    for t in learning_path:
        topic_name = t["topic"]
        data       = progress_data.get(topic_name, {})
        attempts   = data.get("attempts", [])

        if not attempts:
            updated.append(t)
            continue

        # Replay all attempts to get final EMA mastery
        mastery = 0
        for i, score in enumerate(attempts):
            mastery = compute_mastery(mastery, score, attempt_number=i + 1)

        t = dict(t)   # copy
        t["mastery"] = mastery
        t["status"]  = _status_from_mastery(mastery)
        updated.append(t)

    return updated


def _status_from_mastery(mastery: int) -> TopicStatus:
    if mastery >= MASTERY_THRESHOLD:
        return "mastered"
    elif mastery > 0:
        return "in_progress"
    else:
        return "not_started"



def adapt_difficulty(
    current_difficulty: DifficultyLevel,
    recent_scores: list[int],
    window: int = 3,
) -> tuple[DifficultyLevel, str]:
    """
    Adjust the difficulty level based on a rolling window of recent scores.

    Decision logic:
    - If avg of last `window` scores >= MASTERY_THRESHOLD  → move UP one level
    - If avg of last `window` scores < FAIL_THRESHOLD      → move DOWN one level
    - Otherwise                                            → stay the same

    Args:
        current_difficulty : Current DifficultyLevel string.
        recent_scores      : List of recent quiz scores (most recent last).
        window             : How many scores to average.

    Returns:
        Tuple of (new_difficulty, reason_string).
    """
    if not recent_scores:
        return current_difficulty, "No scores yet — keeping current difficulty."

    scores_to_avg = recent_scores[-window:]
    avg           = sum(scores_to_avg) / len(scores_to_avg)
    idx           = DIFFICULTY_LEVELS.index(current_difficulty) \
                    if current_difficulty in DIFFICULTY_LEVELS else 0

    if avg >= MASTERY_THRESHOLD and idx < len(DIFFICULTY_LEVELS) - 1:
        new_level = DIFFICULTY_LEVELS[idx + 1]
        reason    = (
            f"Your average score of {avg:.0f}% over the last {len(scores_to_avg)} "
            f"attempt(s) is excellent — difficulty raised to {new_level}! 🚀"
        )
    elif avg < FAIL_THRESHOLD and idx > 0:
        new_level = DIFFICULTY_LEVELS[idx - 1]
        reason    = (
            f"Your average score of {avg:.0f}% over the last {len(scores_to_avg)} "
            f"attempt(s) suggests this level is too hard — easing to {new_level}. 💪"
        )
    else:
        new_level = current_difficulty
        reason    = (
            f"Your average score of {avg:.0f}% is within range — "
            f"keeping difficulty at {current_difficulty}."
        )

    return new_level, reason


def adapt_difficulty_single(
    current_difficulty: DifficultyLevel,
    score: int,
) -> tuple[DifficultyLevel, str]:
    """
    Single-score variant of adapt_difficulty.
    Used for immediate feedback after one quiz attempt.
    """
    return adapt_difficulty(current_difficulty, [score], window=1)


def get_recommended_difficulty(
    topic: str,
    mastery: int,
    course_level: DifficultyLevel,
) -> DifficultyLevel:
    """
    Recommend a question difficulty for a specific topic based on current mastery.

    Args:
        topic        : Topic name (for future personalisation hooks).
        mastery      : Current mastery % for the topic.
        course_level : The student's overall course difficulty level.

    Returns:
        Recommended DifficultyLevel for practice questions.
    """
    idx = DIFFICULTY_LEVELS.index(course_level) \
          if course_level in DIFFICULTY_LEVELS else 0

    if mastery >= MASTERY_THRESHOLD:
        # Mastered — push harder to solidify
        rec_idx = min(idx + 1, len(DIFFICULTY_LEVELS) - 1)
    elif mastery >= PASS_THRESHOLD:
        # Doing well — stay at current
        rec_idx = idx
    elif mastery >= FAIL_THRESHOLD:
        # Struggling a bit — soften slightly
        rec_idx = max(idx - 1, 0)
    else:
        # Really struggling — go to basics
        rec_idx = max(idx - 2, 0)

    return DIFFICULTY_LEVELS[rec_idx]



def is_topic_ready(
    topic_name: str,
    learning_path: list[dict],
    prerequisite_map: dict[str, list[str]] | None = None,
    strict: bool = False,
) -> tuple[bool, list[str]]:
    """
    Check whether a student is ready to study a given topic.

    Readiness = all topics that appear before this one in the learning path
                have been at least started (mastery > 0), OR prerequisite_map
                is provided and those specific prerequisites are met.

    Args:
        topic_name       : Topic to check.
        learning_path    : Flat ordered list of topic dicts.
        prerequisite_map : Optional {topic: [prerequisite_topics]} map.
        strict           : If True, prerequisites must be MASTERED (not just started).

    Returns:
        (is_ready: bool, blocking_topics: list of unmet prerequisite names)
    """
    threshold = MASTERY_THRESHOLD if strict else 1   # 1% = "started"

    # Build mastery lookup
    mastery_lookup = {t["topic"]: t.get("mastery", 0) for t in learning_path}

    # If explicit prerequisite map provided, use it
    if prerequisite_map and topic_name in prerequisite_map:
        prereqs  = prerequisite_map[topic_name]
        blocking = [p for p in prereqs if mastery_lookup.get(p, 0) < threshold]
        return len(blocking) == 0, blocking

    # Fallback: require all topics that appear before this one in the path
    # to have been at least started (non-strict) or mastered (strict)
    blocking = []
    for t in learning_path:
        if t["topic"] == topic_name:
            break
        if t.get("mastery", 0) < threshold:
            blocking.append(t["topic"])

    return len(blocking) == 0, blocking


def get_next_ready_topic(
    learning_path: list[dict],
    prerequisite_map: dict[str, list[str]] | None = None,
) -> dict | None:
    """
    Return the next topic the student is ready to study.
    Skips mastered topics and topics with unmet prerequisites.

    Returns:
        Topic dict or None if all topics are mastered.
    """
    for t in learning_path:
        if t.get("mastery", 0) >= MASTERY_THRESHOLD:
            continue   # already mastered
        ready, _ = is_topic_ready(t["topic"], learning_path, prerequisite_map)
        if ready:
            return t
    return None



def compute_velocity(attempts: list[int]) -> float:
    """
    Compute the student's learning velocity for a topic.

    Velocity = average improvement per attempt.
    Positive = improving, Negative = declining, 0 = stable.

    Args:
        attempts: List of quiz scores in chronological order.

    Returns:
        Float: average score change per attempt (can be negative).
    """
    if len(attempts) < 2:
        return 0.0
    deltas = [attempts[i] - attempts[i - 1] for i in range(1, len(attempts))]
    return sum(deltas) / len(deltas)


def compute_course_velocity(progress_data: dict) -> dict[str, float]:
    """
    Compute learning velocity for every attempted topic.

    Returns:
        Dict of {topic_name: velocity_float}
    """
    return {
        topic: compute_velocity(data.get("attempts", []))
        for topic, data in progress_data.items()
        if len(data.get("attempts", [])) >= 2
    }


def classify_velocity(velocity: float) -> tuple[str, str]:
    """
    Classify a velocity value into a human-readable label and emoji.

    Returns:
        (label, emoji) e.g. ("Improving fast", "🚀")
    """
    if velocity >= 15:
        return "Improving fast",    "🚀"
    elif velocity >= 5:
        return "Improving",         "📈"
    elif velocity >= -5:
        return "Stable",            "➡️"
    elif velocity >= -15:
        return "Slight decline",    "📉"
    else:
        return "Needs attention",   "⚠️"



def identify_weak_spots(
    learning_path: list[dict],
    progress_data: dict,
    top_n: int = 5,
) -> list[dict]:
    """
    Identify the student's weakest topics that need the most attention.

    A topic is "weak" if:
    - It has been attempted at least once, AND
    - Its mastery is below PASS_THRESHOLD, OR
    - Its velocity is negative (declining performance)

    Args:
        learning_path : Full topic list.
        progress_data : Attempt history per topic.
        top_n         : Return the top N weakest topics.

    Returns:
        List of dicts sorted by weakness score (most urgent first):
        {
            "topic", "unit", "mastery", "attempts",
            "velocity", "velocity_label", "weakness_score"
        }
    """
    weak = []

    for t in learning_path:
        topic_name = t["topic"]
        mastery    = t.get("mastery", 0)
        data       = progress_data.get(topic_name, {})
        attempts   = data.get("attempts", [])

        if not attempts:
            continue   # not yet attempted — skip (not "weak", just "untouched")

        velocity         = compute_velocity(attempts)
        vel_label, _     = classify_velocity(velocity)

        # Weakness score — higher = more urgent
        # Components: low mastery, many failed attempts, declining velocity
        mastery_penalty  = max(0, PASS_THRESHOLD - mastery)      # 0–60
        attempt_penalty  = min(20, len(attempts) * 2)            # cap at 20
        velocity_penalty = max(0, -velocity)                     # 0–∞ (negative vel)
        weakness_score   = mastery_penalty + attempt_penalty + velocity_penalty

        if mastery < PASS_THRESHOLD or velocity < -5:
            weak.append({
                "topic":          topic_name,
                "unit":           t.get("unit", ""),
                "mastery":        mastery,
                "attempts":       len(attempts),
                "best_score":     max(attempts),
                "velocity":       round(velocity, 1),
                "velocity_label": vel_label,
                "weakness_score": round(weakness_score, 1),
            })

    # Sort by weakness score descending (most urgent first)
    weak.sort(key=lambda x: x["weakness_score"], reverse=True)
    return weak[:top_n]


def identify_strong_topics(
    learning_path: list[dict],
    top_n: int = 5,
) -> list[dict]:
    """
    Identify the student's strongest (highest mastery) topics.

    Returns:
        List of dicts sorted by mastery descending.
    """
    attempted = [
        {
            "topic":   t["topic"],
            "unit":    t.get("unit", ""),
            "mastery": t.get("mastery", 0),
            "status":  t.get("status", "not_started"),
        }
        for t in learning_path
        if t.get("mastery", 0) >= PASS_THRESHOLD
    ]
    attempted.sort(key=lambda x: x["mastery"], reverse=True)
    return attempted[:top_n]



def get_review_schedule(
    learning_path: list[dict],
    progress_data: dict,
    today: datetime.date | None = None,
) -> list[dict]:
    """
    Generate a spaced-repetition review schedule.

    Topics that were mastered earlier should be reviewed periodically
    to combat the forgetting curve.

    Args:
        learning_path : Full topic list.
        progress_data : Attempt history per topic.
        today         : Reference date (defaults to today).

    Returns:
        List of topics due for review today, sorted by urgency:
        {"topic", "unit", "mastery", "days_since_last", "review_interval", "due"}
    """
    if today is None:
        today = datetime.date.today()

    due_for_review = []

    for t in learning_path:
        topic_name = t["topic"]
        mastery    = t.get("mastery", 0)
        data       = progress_data.get(topic_name, {})
        attempts   = data.get("attempts", [])

        if not attempts or mastery < PASS_THRESHOLD:
            continue   # not yet at a level worth scheduling

        # Use attempt count to determine review interval (SM-2 inspired)
        n_mastered_attempts = sum(1 for s in attempts if s >= PASS_THRESHOLD)
        interval_idx  = min(n_mastered_attempts - 1, len(SR_INTERVALS) - 1)
        interval_days = SR_INTERVALS[interval_idx]

        # Since we don't track real dates in session, approximate using attempt count
        # In a DB-backed version, last_attempt_date would come from progress_data
        days_since = _estimate_days_since_last(attempts)
        due        = days_since >= interval_days

        if due:
            due_for_review.append({
                "topic":           topic_name,
                "unit":            t.get("unit", ""),
                "mastery":         mastery,
                "days_since_last": days_since,
                "review_interval": interval_days,
                "due":             True,
                "urgency":         days_since - interval_days,   # higher = more overdue
            })

    due_for_review.sort(key=lambda x: x["urgency"], reverse=True)
    return due_for_review


def _estimate_days_since_last(attempts: list[int]) -> int:
    """
    Heuristic: estimate days since last attempt from attempt count.
    In a production system with a DB, this would use real timestamps.
    Here we use a conservative estimate: each attempt ~1 day apart.
    """
    # With no timestamps available, return 1 day per attempt as a floor
    return max(1, len(attempts))



def compute_topic_analytics(
    topic_name: str,
    progress_data: dict,
) -> dict:
    """
    Compute detailed analytics for a single topic.

    Returns:
        {
            "topic", "attempts", "scores", "best", "worst", "avg",
            "latest", "velocity", "velocity_label", "trend",
            "consistency"  (std dev — lower = more consistent)
        }
    """
    data     = progress_data.get(topic_name, {})
    attempts = data.get("attempts", [])

    if not attempts:
        return {
            "topic":            topic_name,
            "attempts":         0,
            "scores":           [],
            "best":             0,
            "worst":            0,
            "avg":              0,
            "latest":           0,
            "velocity":         0.0,
            "velocity_label":   "Not attempted",
            "trend":            "—",
            "consistency":      0.0,
        }

    avg      = sum(attempts) / len(attempts)
    velocity = compute_velocity(attempts)
    vel_label, _ = classify_velocity(velocity)

    # Standard deviation for consistency
    variance    = sum((s - avg) ** 2 for s in attempts) / len(attempts)
    consistency = round(math.sqrt(variance), 1)

    # Trend: compare first half vs second half
    mid    = len(attempts) // 2
    first  = sum(attempts[:mid]) / max(mid, 1)
    second = sum(attempts[mid:]) / max(len(attempts) - mid, 1)
    if second > first + 5:
        trend = "Improving 📈"
    elif second < first - 5:
        trend = "Declining 📉"
    else:
        trend = "Stable ➡️"

    return {
        "topic":          topic_name,
        "attempts":       len(attempts),
        "scores":         attempts,
        "best":           max(attempts),
        "worst":          min(attempts),
        "avg":            round(avg, 1),
        "latest":         attempts[-1],
        "velocity":       round(velocity, 1),
        "velocity_label": vel_label,
        "trend":          trend,
        "consistency":    consistency,
    }


def compute_unit_analytics(
    unit_name: str,
    learning_path: list[dict],
    progress_data: dict,
) -> dict:
    """
    Aggregate analytics for all topics within a unit.

    Returns:
        {
            "unit", "total_topics", "mastered", "in_progress", "not_started",
            "avg_mastery", "completion_pct", "total_attempts",
            "topics": [per-topic analytics dicts]
        }
    """
    unit_topics = [t for t in learning_path if t.get("unit") == unit_name]
    if not unit_topics:
        return {}

    topic_analytics = [
        compute_topic_analytics(t["topic"], progress_data)
        for t in unit_topics
    ]

    masteries      = [t.get("mastery", 0) for t in unit_topics]
    mastered_count = sum(1 for m in masteries if m >= MASTERY_THRESHOLD)
    in_progress_c  = sum(1 for m in masteries if 0 < m < MASTERY_THRESHOLD)
    avg_mastery    = int(sum(masteries) / len(masteries)) if masteries else 0
    total_attempts = sum(a["attempts"] for a in topic_analytics)

    return {
        "unit":            unit_name,
        "total_topics":    len(unit_topics),
        "mastered":        mastered_count,
        "in_progress":     in_progress_c,
        "not_started":     len(unit_topics) - mastered_count - in_progress_c,
        "avg_mastery":     avg_mastery,
        "completion_pct":  int((mastered_count / len(unit_topics)) * 100),
        "total_attempts":  total_attempts,
        "topics":          topic_analytics,
    }


def compute_course_analytics(
    learning_path: list[dict],
    progress_data: dict,
    course: str = "",
    level: str = "Beginner",
) -> dict:
    """
    Full course-level analytics summary.

    Returns:
        {
            "course", "level", "total_topics", "mastered", "in_progress",
            "not_started", "overall_pct", "avg_mastery", "total_attempts",
            "strongest_topics": [...],
            "weakest_topics":   [...],
            "velocities":       {topic: velocity},
            "due_for_review":   [...]
        }
    """
    total_topics   = len(learning_path)
    mastered_count = sum(1 for t in learning_path if t.get("mastery", 0) >= MASTERY_THRESHOLD)
    in_progress_c  = sum(1 for t in learning_path if 0 < t.get("mastery", 0) < MASTERY_THRESHOLD)
    not_started_c  = total_topics - mastered_count - in_progress_c
    avg_mastery    = (
        int(sum(t.get("mastery", 0) for t in learning_path) / total_topics)
        if total_topics else 0
    )
    overall_pct    = int((mastered_count / total_topics) * 100) if total_topics else 0
    total_attempts = sum(len(v.get("attempts", [])) for v in progress_data.values())

    return {
        "course":           course,
        "level":            level,
        "total_topics":     total_topics,
        "mastered":         mastered_count,
        "in_progress":      in_progress_c,
        "not_started":      not_started_c,
        "overall_pct":      overall_pct,
        "avg_mastery":      avg_mastery,
        "total_attempts":   total_attempts,
        "strongest_topics": identify_strong_topics(learning_path, top_n=5),
        "weakest_topics":   identify_weak_spots(learning_path, progress_data, top_n=5),
        "velocities":       compute_course_velocity(progress_data),
        "due_for_review":   get_review_schedule(learning_path, progress_data),
    }



def recommend_next_actions(
    learning_path: list[dict],
    progress_data: dict,
    current_difficulty: DifficultyLevel,
    n: int = 3,
) -> list[dict]:
    """
    Generate prioritised study action recommendations.

    Priority order:
    1. Overdue spaced-repetition reviews
    2. Topics in-progress (mastery > 0 but < threshold)
    3. Weak spots with declining velocity
    4. Next unstarted topic in the path

    Args:
        n : Maximum number of recommendations to return.

    Returns:
        List of recommendation dicts:
        {"priority": int, "action": str, "topic": str, "reason": str, "type": str}
    """
    recommendations = []
    priority        = 1

    # 1 — Overdue reviews
    due = get_review_schedule(learning_path, progress_data)
    for item in due[:2]:
        recommendations.append({
            "priority": priority,
            "type":     "review",
            "topic":    item["topic"],
            "action":   f"Review '{item['topic']}'",
            "reason":   (
                f"You haven't practised this in a while. "
                f"Current mastery: {item['mastery']}%."
            ),
        })
        priority += 1

    # 2 — In-progress topics (mastery > 0 but below threshold)
    in_progress = [
        t for t in learning_path
        if 0 < t.get("mastery", 0) < MASTERY_THRESHOLD
    ]
    for t in in_progress[:2]:
        m = t.get("mastery", 0)
        recommendations.append({
            "priority": priority,
            "type":     "continue",
            "topic":    t["topic"],
            "action":   f"Continue '{t['topic']}'",
            "reason":   (
                f"You're at {m}% mastery — "
                f"just {MASTERY_THRESHOLD - m}% more to master this topic!"
            ),
        })
        priority += 1

    # 3 — Weak spots
    weak = identify_weak_spots(learning_path, progress_data, top_n=2)
    for w in weak:
        if not any(r["topic"] == w["topic"] for r in recommendations):
            recommendations.append({
                "priority": priority,
                "type":     "drill",
                "topic":    w["topic"],
                "action":   f"Drill '{w['topic']}'",
                "reason":   (
                    f"Mastery is only {w['mastery']}% "
                    f"({w['velocity_label']}). Focus here."
                ),
            })
            priority += 1

    # 4 — Next unstarted topic
    next_t = get_next_ready_topic(learning_path)
    if next_t and not any(r["topic"] == next_t["topic"] for r in recommendations):
        recommendations.append({
            "priority": priority,
            "type":     "new",
            "topic":    next_t["topic"],
            "action":   f"Start '{next_t['topic']}'",
            "reason":   "This is the next topic in your learning path.",
        })

    return recommendations[:n]


def generate_ai_recommendations(
    analytics: dict,
    course: str,
    level: str,
) -> str:
    """
    Ask llama3 to write personalised study recommendations
    based on the course analytics summary.

    Args:
        analytics : Output of compute_course_analytics().
        course    : Course name.
        level     : Student level.

    Returns:
        Plain text recommendation paragraph.
    """
    weak_names    = [w["topic"] for w in analytics.get("weakest_topics", [])]
    strong_names  = [s["topic"] for s in analytics.get("strongest_topics", [])]
    due_names     = [d["topic"] for d in analytics.get("due_for_review", [])]

    prompt = f"""
You are GuruAI, an expert AI tutor for "{course}".
Student level: {level}.

Course analytics:
- Overall completion : {analytics.get('overall_pct', 0)}%
- Average mastery    : {analytics.get('avg_mastery', 0)}%
- Topics mastered    : {analytics.get('mastered', 0)} / {analytics.get('total_topics', 0)}
- Total quiz attempts: {analytics.get('total_attempts', 0)}
- Strongest topics   : {', '.join(strong_names) or 'None yet'}
- Weakest topics     : {', '.join(weak_names) or 'None'}
- Due for review     : {', '.join(due_names) or 'None'}

Write 3–4 specific, actionable study recommendations for this student.
Be warm, direct, and encouraging. Use bullet points.
Focus on what they should do TODAY to make the most progress.
Keep it under 120 words.
"""
    try:
        return generate(prompt).strip()
    except Exception:
        # Fallback plain text
        lines = ["Here are your recommended next steps:"]
        if weak_names:
            lines.append(f"• Focus on: {', '.join(weak_names[:2])}")
        if due_names:
            lines.append(f"• Review: {', '.join(due_names[:2])}")
        lines.append("• Keep up the great work! Consistency is key.")
        return "\n".join(lines)



def rebuild_path_for_level(
    syllabus: list[dict],
    new_level: DifficultyLevel,
    existing_path: list[dict] | None = None,
) -> list[dict]:
    """
    Rebuild the learning path when the student's level changes.
    Preserves mastery scores for topics the student has already attempted.

    Args:
        syllabus      : Parsed syllabus (list of {unit, topics}).
        new_level     : The new difficulty level.
        existing_path : The current path (to preserve earned mastery).

    Returns:
        New flat learning path list.
    """
    # Build mastery lookup from existing path
    mastery_lookup: dict[str, int] = {}
    status_lookup: dict[str, str]  = {}
    if existing_path:
        for t in existing_path:
            mastery_lookup[t["topic"]] = t.get("mastery", 0)
            status_lookup[t["topic"]]  = t.get("status", "not_started")

    # Flat topic list
    all_topics: list[dict] = []
    for unit in syllabus:
        for topic in unit["topics"]:
            all_topics.append({
                "unit":    unit["unit"],
                "topic":   topic,
                "mastery": mastery_lookup.get(topic, 0),
                "status":  status_lookup.get(topic, "not_started"),
            })

    # Pre-master early topics based on level
    skip_map = {
        "Beginner":     0,
        "Elementary":   0,
        "Intermediate": max(0, len(all_topics) // 5),
        "Advanced":     max(0, len(all_topics) // 3),
        "Expert":       max(0, len(all_topics) // 2),
    }
    skip_n = skip_map.get(new_level, 0)
    for i in range(skip_n):
        # Only auto-master if not already tracked from a real attempt
        if all_topics[i]["mastery"] == 0:
            all_topics[i]["mastery"] = 100
            all_topics[i]["status"]  = "mastered"

    return all_topics


def reorder_path_by_weakness(
    learning_path: list[dict],
    progress_data: dict,
) -> list[dict]:
    """
    Temporarily reorder the learning path to surface weak topics first.
    Mastered topics stay at the bottom. Unstarted topics keep original order.

    Returns:
        Reordered copy of the learning path.
    """
    mastered     = [t for t in learning_path if t.get("mastery", 0) >= MASTERY_THRESHOLD]
    weak         = identify_weak_spots(learning_path, progress_data, top_n=20)
    weak_names   = [w["topic"] for w in weak]
    in_progress  = [t for t in learning_path
                    if t["topic"] in weak_names]
    not_started  = [t for t in learning_path
                    if t.get("mastery", 0) == 0
                    and t["topic"] not in weak_names]

    reordered = in_progress + not_started + mastered

    # Re-index (preserve other fields)
    return reordered