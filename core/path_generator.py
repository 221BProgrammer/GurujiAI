"""
GuruAI - core/path_generator.py
Generates and manages personalised learning paths.
Provides:
  • Initial path generation from syllabus + detected level
  • AI-powered path optimisation (reorder based on dependencies)
  • Dynamic path reordering (surface weak/priority topics)
  • Path segmentation (daily/weekly study plans)
  • Milestone detection and celebration triggers
  • Path comparison (before vs after level change)
  • Prerequisite-aware topic ordering
  • Path export (JSON, Markdown, plain text)
  • Path statistics and ETA estimation
"""

import math
import json
from typing import Literal

from core.llm_client import generate_json, generate

DifficultyLevel = Literal["Beginner", "Elementary", "Intermediate", "Advanced", "Expert"]

DIFFICULTY_LEVELS: list[str] = [
    "Beginner", "Elementary", "Intermediate", "Advanced", "Expert"
]

MASTERY_THRESHOLD    = 80    # % to mark topic as mastered
PASS_THRESHOLD       = 60    # % acceptable performance
TOPICS_PER_DAY       = 2     # assumed study capacity
MINS_PER_TOPIC       = 45    # estimated minutes per topic session
REVIEW_RATIO         = 0.20  # 20% extra time for revision sessions



def _topic_dict(unit: str, topic: str, mastery: int = 0, status: str = "not_started") -> dict:
    """Create a standard topic dict for the learning path."""
    return {
        "unit":    unit,
        "topic":   topic,
        "mastery": mastery,
        "status":  status,   # not_started | in_progress | mastered
    }


def _mastery_status(mastery: int) -> str:
    if mastery >= MASTERY_THRESHOLD:
        return "mastered"
    elif mastery > 0:
        return "in_progress"
    return "not_started"


def _flatten_syllabus(syllabus: list[dict]) -> list[dict]:
    """Convert nested syllabus into a flat ordered list of topic dicts."""
    flat = []
    for unit in syllabus:
        for topic in unit.get("topics", []):
            flat.append(_topic_dict(unit["unit"], topic))
    return flat


def _skip_count_for_level(total_topics: int, level: DifficultyLevel) -> int:
    """How many early topics to auto-master based on the student's level."""
    skip_map = {
        "Beginner":     0,
        "Elementary":   0,
        "Intermediate": max(0, total_topics // 5),
        "Advanced":     max(0, total_topics // 3),
        "Expert":       max(0, total_topics // 2),
    }
    return skip_map.get(level, 0)


def _apply_level_skip(path: list[dict], level: DifficultyLevel) -> list[dict]:
    """
    Pre-master early topics based on the student's level.
    Only marks topics that have no existing mastery (mastery == 0).
    """
    skip_n = _skip_count_for_level(len(path), level)
    for i in range(min(skip_n, len(path))):
        if path[i]["mastery"] == 0:
            path[i]["mastery"] = 100
            path[i]["status"]  = "mastered"
    return path


def generate_initial_path(
    syllabus: list[dict],
    level: DifficultyLevel = "Beginner",
    existing_mastery: dict[str, int] | None = None,
) -> list[dict]:
    """
    Generate the initial learning path from a parsed syllabus.

    Args:
        syllabus         : List of {unit, topics} dicts.
        level            : Student's detected difficulty level.
        existing_mastery : Optional {topic_name: mastery_%} from a previous session.

    Returns:
        Flat ordered list of topic dicts:
        [{"unit", "topic", "mastery", "status"}, ...]
    """
    path = _flatten_syllabus(syllabus)

    # Apply any existing mastery from prior sessions
    if existing_mastery:
        for t in path:
            m = existing_mastery.get(t["topic"], 0)
            if m > 0:
                t["mastery"] = m
                t["status"]  = _mastery_status(m)

    # Auto-master early topics based on level (only those not already tracked)
    path = _apply_level_skip(path, level)

    return path


def generate_ai_optimised_path(
    syllabus: list[dict],
    course: str,
    level: DifficultyLevel = "Beginner",
    weak_topics: list[str] | None = None,
) -> list[dict]:
    """
    Ask llama3 to suggest the optimal topic ordering considering
    prerequisite relationships and pedagogical sequencing.

    Args:
        syllabus     : Parsed syllabus.
        course       : Course name.
        level        : Student's level.
        weak_topics  : Topics the student previously struggled with.

    Returns:
        Reordered flat list of topic dicts.
    """
    all_topics = [t for unit in syllabus for t in unit.get("topics", [])]
    unit_map   = {
        t: unit["unit"]
        for unit in syllabus
        for t in unit.get("topics", [])
    }

    weak_block = (
        f"\nThe student previously struggled with: {weak_topics}. "
        "Place these topics slightly earlier (after their prerequisites) "
        "so they get more practice time.\n"
        if weak_topics else ""
    )

    system = (
        "You are an expert curriculum sequencer. "
        "Respond ONLY with valid JSON — no explanation, no markdown fences."
    )
    prompt = f"""
Course: "{course}"
Student level: {level}
{weak_block}
Here are all the topics in their original syllabus order:
{json.dumps(all_topics, indent=2)}

Reorder these topics into the optimal learning sequence considering:
1. Prerequisites — easier/foundational topics must come before harder ones.
2. Conceptual flow — related topics should be grouped together.
3. The student's level ({level}) — skip or compress early basics if Advanced/Expert.
4. Weak topics should appear early enough to get more practice.

Return a JSON array of topic name strings in the optimal order:
["Topic 1", "Topic 2", "Topic 3", ...]

Rules:
- Include ALL topics from the input list — do not drop any.
- Only reorder — do not add or rename topics.
- Return exactly {len(all_topics)} topic name strings.
"""
    try:
        result = generate_json(prompt, system_prompt=system)
        if isinstance(result, list) and len(result) == len(all_topics):
            # Rebuild path in AI-suggested order
            reordered = []
            seen      = set()
            for topic_name in result:
                if topic_name in unit_map and topic_name not in seen:
                    reordered.append(_topic_dict(unit_map[topic_name], topic_name))
                    seen.add(topic_name)
            # Append any topics the AI missed (safety net)
            for topic_name in all_topics:
                if topic_name not in seen:
                    reordered.append(_topic_dict(unit_map.get(topic_name, ""), topic_name))

            return _apply_level_skip(reordered, level)
    except Exception:
        pass

    # Fallback: standard path
    return generate_initial_path(syllabus, level)



def reorder_by_priority(
    path: list[dict],
    progress_data: dict,
    mode: Literal["weakness", "quick_wins", "sequential"] = "sequential",
) -> list[dict]:
    """
    Dynamically reorder the path based on a prioritisation strategy.

    Modes:
    - sequential  : Original syllabus order (default).
    - weakness    : Surface weak/struggling topics first.
    - quick_wins  : Surface almost-mastered topics first (close to threshold).

    Args:
        path          : Current learning path.
        progress_data : {topic_name: {"attempts": [...], "mastery": int}}.
        mode          : Prioritisation strategy.

    Returns:
        Reordered copy of the path.
    """
    if mode == "sequential":
        return list(path)

    mastered     = [t for t in path if t.get("mastery", 0) >= MASTERY_THRESHOLD]
    not_mastered = [t for t in path if t.get("mastery", 0) < MASTERY_THRESHOLD]

    if mode == "weakness":
        # Sort unmastered: most attempted + lowest mastery first
        def weakness_score(t: dict) -> float:
            attempts = len(progress_data.get(t["topic"], {}).get("attempts", []))
            mastery  = t.get("mastery", 0)
            # High attempts + low mastery = high weakness score
            return (attempts * 2) + (100 - mastery)

        not_mastered = sorted(not_mastered, key=weakness_score, reverse=True)

    elif mode == "quick_wins":
        # Sort: closest to mastery threshold first
        def proximity_score(t: dict) -> float:
            mastery = t.get("mastery", 0)
            if mastery == 0:
                return 999   # push unstarted to end
            return MASTERY_THRESHOLD - mastery   # lower = closer to mastery

        not_mastered = sorted(not_mastered, key=proximity_score)

    reordered = not_mastered + mastered
    return reordered


def insert_review_topics(
    path: list[dict],
    review_topics: list[str],
    interval: int = 5,
) -> list[dict]:
    """
    Insert spaced-repetition review checkpoints into the path.
    Every `interval` topics, a review topic is inserted.

    Args:
        path          : Current learning path.
        review_topics : Topic names to insert as review checkpoints.
        interval      : How often to insert a review (every N topics).

    Returns:
        New path with review entries inserted.
    """
    if not review_topics:
        return list(path)

    result       = []
    review_queue = list(review_topics)
    review_idx   = 0

    for i, topic in enumerate(path):
        result.append(topic)
        if (i + 1) % interval == 0 and review_idx < len(review_queue):
            review_name = review_queue[review_idx]
            # Find unit for review topic
            unit_name = next(
                (t["unit"] for t in path if t["topic"] == review_name),
                "Review"
            )
            result.append({
                "unit":    unit_name,
                "topic":   review_name,
                "mastery": next(
                    (t.get("mastery", 0) for t in path if t["topic"] == review_name),
                    0
                ),
                "status":  "review",   # special status for review checkpoints
                "is_review": True,
            })
            review_idx += 1

    return result



def segment_into_daily_plan(
    path: list[dict],
    topics_per_day: int = TOPICS_PER_DAY,
    include_review: bool = True,
) -> list[dict]:
    """
    Segment the learning path into daily study sessions.

    Args:
        path            : Full learning path.
        topics_per_day  : How many new topics to cover per day.
        include_review  : Add a review session every 5 days.

    Returns:
        List of day dicts:
        [{"day": int, "topics": [...], "is_review_day": bool, "estimated_mins": int}]
    """
    # Only segment unmastered topics
    remaining = [t for t in path if t.get("mastery", 0) < MASTERY_THRESHOLD]
    if not remaining:
        return []

    days    = []
    day_num = 1
    idx     = 0

    while idx < len(remaining):
        day_topics = remaining[idx: idx + topics_per_day]
        is_review  = include_review and (day_num % 5 == 0)
        est_mins   = len(day_topics) * MINS_PER_TOPIC
        if is_review:
            est_mins = int(est_mins * (1 + REVIEW_RATIO))

        days.append({
            "day":            day_num,
            "topics":         day_topics,
            "is_review_day":  is_review,
            "estimated_mins": est_mins,
            "topic_names":    [t["topic"] for t in day_topics],
        })
        idx     += topics_per_day
        day_num += 1

    return days


def segment_into_weekly_plan(
    path: list[dict],
    topics_per_day: int = TOPICS_PER_DAY,
    days_per_week: int  = 5,
) -> list[dict]:
    """
    Segment the path into weekly study blocks.

    Returns:
        List of week dicts:
        [{"week": int, "days": [...], "topics": [...], "estimated_hours": float}]
    """
    daily_plan = segment_into_daily_plan(path, topics_per_day)
    if not daily_plan:
        return []

    weeks      = []
    week_num   = 1
    day_chunks = [
        daily_plan[i: i + days_per_week]
        for i in range(0, len(daily_plan), days_per_week)
    ]

    for chunk in day_chunks:
        all_topic_names  = [t for day in chunk for t in day["topic_names"]]
        total_mins       = sum(d["estimated_mins"] for d in chunk)

        weeks.append({
            "week":             week_num,
            "days":             chunk,
            "topics":           all_topic_names,
            "total_days":       len(chunk),
            "estimated_hours":  round(total_mins / 60, 1),
        })
        week_num += 1

    return weeks


def generate_ai_study_plan(
    path: list[dict],
    course: str,
    days_available: int,
    level: DifficultyLevel = "Intermediate",
) -> str:
    """
    Ask llama3 to write a prose study plan for the remaining topics.

    Args:
        path           : Current learning path.
        course         : Course name.
        days_available : How many days the student has.
        level          : Student's level.

    Returns:
        Plain text study plan.
    """
    remaining = [t["topic"] for t in path if t.get("mastery", 0) < MASTERY_THRESHOLD]
    if not remaining:
        return "🎉 You've mastered all topics! Nothing left to plan."

    prompt = f"""
Create a {days_available}-day study plan for these remaining topics in "{course}":
{chr(10).join(f"- {t}" for t in remaining[:20])}

Student level: {level}
Topics per day: approximately {TOPICS_PER_DAY}

Rules:
- Distribute topics sensibly across {days_available} days.
- Group related topics on the same day.
- Include one revision day every 5 days.
- Add a brief study tip for each day.
- Format each line as: Day N: [Topic 1, Topic 2] — Tip: ...
- End with a motivating closing sentence.

Keep it concise and actionable.
"""
    try:
        return generate(prompt).strip()
    except Exception:
        # Plain fallback
        tpd    = TOPICS_PER_DAY
        lines  = [f"📅 {days_available}-Day Study Plan for {course}", ""]
        for day in range(1, days_available + 1):
            start   = (day - 1) * tpd
            chunk   = remaining[start: start + tpd]
            if not chunk:
                break
            lines.append(f"Day {day}: {', '.join(chunk)}")
        lines.append("\nStay consistent — a little every day goes a long way! 💪")
        return "\n".join(lines)



def check_milestones(
    path: list[dict],
    previous_mastered_count: int,
) -> list[dict]:
    """
    Detect learning milestones to celebrate after a study session.

    Milestones:
    - First topic mastered
    - 25%, 50%, 75%, 100% of course complete
    - First unit fully mastered
    - 5, 10, 20 topics mastered

    Args:
        path                    : Current learning path.
        previous_mastered_count : Number of mastered topics before this session.

    Returns:
        List of milestone dicts: {"type": str, "message": str, "emoji": str}
    """
    milestones   = []
    mastered     = [t for t in path if t.get("mastery", 0) >= MASTERY_THRESHOLD]
    total        = len(path)
    current_n    = len(mastered)

    if total == 0:
        return []

    pct = int((current_n / total) * 100)

    # First topic mastered
    if previous_mastered_count == 0 and current_n >= 1:
        milestones.append({
            "type":    "first_topic",
            "emoji":   "🌱",
            "message": "You've mastered your first topic! Every expert starts here.",
        })

    # Count-based milestones
    count_milestones = {
        5:  ("5_topics",  "🎯", "5 topics mastered! You're building real momentum."),
        10: ("10_topics", "🔥", "10 topics down! You're on fire — keep going!"),
        20: ("20_topics", "⚡", "20 topics mastered! You're making incredible progress."),
    }
    for count, (mtype, emoji, msg) in count_milestones.items():
        if previous_mastered_count < count <= current_n:
            milestones.append({"type": mtype, "emoji": emoji, "message": msg})

    # Percentage milestones
    pct_milestones = {
        25:  ("25_pct",  "🥉", "25% of the course complete! Great start."),
        50:  ("50_pct",  "🥈", "Halfway there! You've mastered 50% of the course."),
        75:  ("75_pct",  "🥇", "75% complete! The finish line is in sight."),
        100: ("complete","🏆", "🎉 Course Complete! You've mastered every topic!"),
    }
    for threshold, (mtype, emoji, msg) in pct_milestones.items():
        prev_pct = int((previous_mastered_count / total) * 100)
        if prev_pct < threshold <= pct:
            milestones.append({"type": mtype, "emoji": emoji, "message": msg})

    # Unit completion milestones
    units_map: dict[str, list[dict]] = {}
    for t in path:
        units_map.setdefault(t["unit"], []).append(t)

    for unit_name, unit_topics in units_map.items():
        unit_mastered_now  = sum(1 for t in unit_topics if t.get("mastery", 0) >= MASTERY_THRESHOLD)
        unit_total         = len(unit_topics)
        if unit_mastered_now == unit_total and unit_total > 0:
            # Check if this is new (at least one topic was mastered this session)
            prev_unit_mastered = max(0, unit_mastered_now - (current_n - previous_mastered_count))
            if prev_unit_mastered < unit_total:
                milestones.append({
                    "type":    "unit_complete",
                    "emoji":   "📚",
                    "message": f"Unit '{unit_name}' fully mastered! Excellent work.",
                })

    return milestones



def compute_path_stats(
    path: list[dict],
    progress_data: dict | None = None,
    topics_per_day: int = TOPICS_PER_DAY,
) -> dict:
    """
    Compute statistics and ETA for completing the learning path.

    Args:
        path            : Full learning path.
        progress_data   : Optional attempt history.
        topics_per_day  : Study capacity assumption.

    Returns:
        {
            "total_topics"      : int,
            "mastered"          : int,
            "in_progress"       : int,
            "not_started"       : int,
            "completion_pct"    : int,
            "avg_mastery"       : int,
            "total_attempts"    : int,
            "estimated_days"    : int,
            "estimated_hours"   : float,
            "units"             : dict of unit stats,
        }
    """
    total_topics   = len(path)
    mastered_count = sum(1 for t in path if t.get("mastery", 0) >= MASTERY_THRESHOLD)
    in_progress_c  = sum(1 for t in path if 0 < t.get("mastery", 0) < MASTERY_THRESHOLD)
    not_started_c  = total_topics - mastered_count - in_progress_c
    avg_mastery    = (
        int(sum(t.get("mastery", 0) for t in path) / total_topics)
        if total_topics else 0
    )
    completion_pct = int((mastered_count / total_topics) * 100) if total_topics else 0
    total_attempts = (
        sum(len(v.get("attempts", [])) for v in progress_data.values())
        if progress_data else 0
    )

    # ETA
    remaining      = total_topics - mastered_count
    est_days       = math.ceil(remaining / max(topics_per_day, 1))
    est_hours      = round((remaining * MINS_PER_TOPIC) / 60, 1)

    # Per-unit stats
    units_map: dict[str, list[dict]] = {}
    for t in path:
        units_map.setdefault(t["unit"], []).append(t)

    unit_stats = {}
    for unit_name, topics in units_map.items():
        u_mastered = sum(1 for t in topics if t.get("mastery", 0) >= MASTERY_THRESHOLD)
        u_avg      = int(sum(t.get("mastery", 0) for t in topics) / len(topics))
        unit_stats[unit_name] = {
            "total":         len(topics),
            "mastered":      u_mastered,
            "completion_pct": int((u_mastered / len(topics)) * 100),
            "avg_mastery":   u_avg,
        }

    return {
        "total_topics":   total_topics,
        "mastered":       mastered_count,
        "in_progress":    in_progress_c,
        "not_started":    not_started_c,
        "completion_pct": completion_pct,
        "avg_mastery":    avg_mastery,
        "total_attempts": total_attempts,
        "estimated_days": est_days,
        "estimated_hours": est_hours,
        "units":          unit_stats,
    }



def compare_paths(
    old_path: list[dict],
    new_path: list[dict],
) -> dict:
    """
    Compare two learning paths (e.g. before and after a level change).

    Returns:
        {
            "added_to_mastered"   : topics newly pre-mastered,
            "removed_from_mastered: topics that lost mastered status,
            "order_changed"       : bool,
            "total_change"        : int (net change in mastered count),
        }
    """
    old_mastered = {t["topic"] for t in old_path if t.get("mastery", 0) >= MASTERY_THRESHOLD}
    new_mastered = {t["topic"] for t in new_path if t.get("mastery", 0) >= MASTERY_THRESHOLD}

    old_order = [t["topic"] for t in old_path]
    new_order = [t["topic"] for t in new_path]

    return {
        "added_to_mastered":    list(new_mastered - old_mastered),
        "removed_from_mastered":list(old_mastered - new_mastered),
        "order_changed":        old_order != new_order,
        "total_change":         len(new_mastered) - len(old_mastered),
    }



def generate_prerequisite_map(
    syllabus: list[dict],
    course: str,
) -> dict[str, list[str]]:
    """
    Ask llama3 to identify prerequisite relationships between topics.

    Args:
        syllabus : Parsed syllabus.
        course   : Course name.

    Returns:
        Dict of {topic: [prerequisite_topics]}
        e.g. {"Recursion": ["Functions", "Loops"]}
    """
    all_topics = [t for unit in syllabus for t in unit.get("topics", [])]
    system     = (
        "You are a curriculum expert. "
        "Respond ONLY with valid JSON — no explanation, no markdown fences."
    )
    prompt = f"""
Course: "{course}"
All topics:
{json.dumps(all_topics, indent=2)}

For each topic that has prerequisites, identify which other topics
from the list above should be learned first.

Return a JSON object where keys are topic names and values are
lists of prerequisite topic names (from the same list):
{{
  "Recursion": ["Functions", "Loops"],
  "OOP": ["Functions", "Variables & Data Types"]
}}

Rules:
- Only include topics that genuinely need prerequisites.
- Prerequisites must come from the topic list above.
- If a topic has no prerequisites, omit it from the output.
- Keep prerequisite lists short (1–3 items max).
"""
    try:
        result = generate_json(prompt, system_prompt=system)
        if isinstance(result, dict):
            # Validate — all keys and values must be in all_topics
            valid_map = {}
            for topic, prereqs in result.items():
                if topic in all_topics and isinstance(prereqs, list):
                    valid_prereqs = [p for p in prereqs if p in all_topics and p != topic]
                    if valid_prereqs:
                        valid_map[topic] = valid_prereqs
            return valid_map
    except Exception:
        pass
    return {}



def export_path_json(path: list[dict], indent: int = 2) -> str:
    """Serialise the learning path to a JSON string."""
    return json.dumps(path, indent=indent, ensure_ascii=False)


def export_path_markdown(
    path: list[dict],
    course: str = "",
    show_mastery: bool = True,
) -> str:
    """
    Convert the learning path to a readable Markdown document.

    Returns:
        Markdown string with unit headers and topic list.
    """
    lines = []
    if course:
        lines.append(f"# {course} — Learning Path\n")

    current_unit = None
    for t in path:
        if t["unit"] != current_unit:
            current_unit = t["unit"]
            lines.append(f"\n## {current_unit}\n")

        mastery = t.get("mastery", 0)
        status  = t.get("status", "not_started")
        icon    = "✅" if mastery >= MASTERY_THRESHOLD else ("📖" if mastery > 0 else "⭕")
        mastery_str = f" — {mastery}%" if show_mastery else ""

        lines.append(f"- {icon} {t['topic']}{mastery_str}")

    return "\n".join(lines)


def export_path_text(path: list[dict], course: str = "") -> str:
    """
    Export a plain-text summary of the learning path.
    Suitable for copying into notes or sharing.
    """
    lines = []
    if course:
        lines.append(f"Learning Path: {course}")
        lines.append("=" * (len(course) + 15))
        lines.append("")

    current_unit = None
    idx          = 1
    for t in path:
        if t["unit"] != current_unit:
            current_unit = t["unit"]
            lines.append(f"\n[{current_unit}]")

        mastery = t.get("mastery", 0)
        status  = "DONE" if mastery >= MASTERY_THRESHOLD else (
                  f"{mastery}%" if mastery > 0 else "TODO")
        lines.append(f"  {idx:02d}. {t['topic']} [{status}]")
        idx += 1

    return "\n".join(lines)



def rebuild_path(
    syllabus: list[dict],
    new_level: DifficultyLevel,
    existing_path: list[dict] | None = None,
    preserve_mastery: bool = True,
) -> list[dict]:
    """
    Rebuild the learning path when the student's level changes.
    Optionally preserves mastery scores from the existing path.

    Args:
        syllabus          : Parsed syllabus.
        new_level         : New difficulty level.
        existing_path     : Current path (to preserve earned mastery).
        preserve_mastery  : If True, keep mastery scores for attempted topics.

    Returns:
        New flat learning path list.
    """
    # Build mastery lookup from existing path
    mastery_lookup: dict[str, int] = {}
    if preserve_mastery and existing_path:
        for t in existing_path:
            if t.get("mastery", 0) > 0:
                mastery_lookup[t["topic"]] = t["mastery"]

    return generate_initial_path(
        syllabus    = syllabus,
        level       = new_level,
        existing_mastery = mastery_lookup if preserve_mastery else None,
    )


def get_current_topic(path: list[dict]) -> dict | None:
    """Return the first non-mastered topic in the path (the student's current topic)."""
    return next(
        (t for t in path if t.get("mastery", 0) < MASTERY_THRESHOLD),
        None
    )


def get_next_topic(path: list[dict], current_topic_name: str) -> dict | None:
    """
    Return the topic that comes after the given topic in the path,
    skipping already-mastered ones.

    Args:
        path                : Full learning path.
        current_topic_name  : Name of the topic just completed.

    Returns:
        Next topic dict or None if at the end of the path.
    """
    found = False
    for t in path:
        if found and t.get("mastery", 0) < MASTERY_THRESHOLD:
            return t
        if t["topic"] == current_topic_name:
            found = True
    return None


def update_topic_mastery(
    path: list[dict],
    topic_name: str,
    new_mastery: int,
) -> list[dict]:
    """
    Update mastery for a single topic in the path.
    Returns the updated path (mutates in place and returns).

    Args:
        path        : Full learning path.
        topic_name  : Topic to update.
        new_mastery : New mastery percentage (0–100).

    Returns:
        Updated path.
    """
    for t in path:
        if t["topic"] == topic_name:
            t["mastery"] = max(0, min(100, new_mastery))
            t["status"]  = _mastery_status(t["mastery"])
            break
    return path