"""
GuruAI - utils/session_manager.py
Centralised manager for all st.session_state operations.
Provides:
  • Initialisation of all session keys with safe defaults
  • Typed getters and setters for every key
  • State reset functions (full, partial, per-section)
  • State snapshot & restore (for undo / back navigation)
  • State validation (detect corrupted/incomplete state)
  • State migration (handle schema changes across versions)
  • Debug helper (dump full state to dict)
All functions operate on st.session_state directly.
Never import Streamlit pages here — this module is dependency-free
except for streamlit itself and config.
"""

import json
import copy
import datetime
import streamlit as st

from config import (
    SK_COURSE, SK_TOPIC, SK_SYLLABUS,
    SK_LEVEL, SK_DIFFICULTY,
    SK_LEARNING_PATH, SK_PROGRESS,
    SK_CHAT_HISTORY, SK_CURRENT_QUIZ,
    SK_QUIZ_ANSWERS,
    DIFFICULTY_LEVELS,
)

STATE_VERSION = "1.0.0"

_DEFAULTS: dict = {
    "_state_version":        STATE_VERSION,
    "_session_start":        None,          # set to datetime on init
    SK_COURSE:               None,          # str: selected course name
    SK_SYLLABUS:             None,          # list[dict]: parsed syllabus
    "_selected_category":    None,          # str: UI-only category selection
    SK_LEVEL:                "Beginner",    # DifficultyLevel
    SK_DIFFICULTY:           "Beginner",    # DifficultyLevel (adaptive)
    "_assessment_quiz":      None,          # list[dict]: generated quiz questions
    "_assessment_answers":   {},            # {qid: answer}
    "_assessment_submitted": False,         # bool
    "_assessment_score":     None,          # int: score %
    "_assessment_skipped":   False,         # bool: user skipped assessment
    SK_LEARNING_PATH:        [],            # list[dict]: flat topic list
    SK_TOPIC:                None,          # str: currently active topic
    SK_PROGRESS:             {},            # {topic: {attempts: [], mastery: int}}
    SK_CHAT_HISTORY:         [],            # list[{role, content}]
    SK_CURRENT_QUIZ:         None,          # list[dict]: active practice quiz
    SK_QUIZ_ANSWERS:         {},            # {qid: answer}
    "_quiz_submitted":       False,
    "_quiz_score":           None,
    "_grading":              {},
    "_new_difficulty":       None,
    "_doubt_history":        [],            # list[doubt dicts]
    "_active_doubt_id":      None,
    "_study_goal":           "",
    "_streak":               1,
    "_quote":                "",
    "_feedback_text":        "",
    "_ai_generated_syllabus": None,         # temp: preview before save
    "_snapshots":            [],            # list of state snapshots
}

_SNAPSHOT_EXCLUDE = {
    "_snapshots",
    "_session_start",
    "_state_version",
    SK_CHAT_HISTORY,      # can be large
    "_doubt_history",     # can be large
}

_SECTION_KEYS = {
    "course": [
        SK_COURSE, SK_SYLLABUS, "_selected_category",
        SK_LEVEL, SK_DIFFICULTY,
        SK_LEARNING_PATH, SK_TOPIC, SK_PROGRESS,
        SK_CHAT_HISTORY, SK_CURRENT_QUIZ, SK_QUIZ_ANSWERS,
        "_quiz_submitted", "_quiz_score", "_grading",
        "_assessment_quiz", "_assessment_answers",
        "_assessment_submitted", "_assessment_score",
        "_assessment_skipped", "_doubt_history",
        "_active_doubt_id", "_feedback_text",
        "_ai_generated_syllabus", "_new_difficulty",
    ],
    "assessment": [
        SK_LEVEL, SK_DIFFICULTY,
        "_assessment_quiz", "_assessment_answers",
        "_assessment_submitted", "_assessment_score",
        "_assessment_skipped",
        SK_LEARNING_PATH, SK_PROGRESS,
        SK_CHAT_HISTORY, SK_CURRENT_QUIZ, SK_QUIZ_ANSWERS,
        "_quiz_submitted", "_quiz_score", "_grading",
        "_new_difficulty",
    ],
    "learning": [
        SK_CHAT_HISTORY,
        SK_CURRENT_QUIZ, SK_QUIZ_ANSWERS,
        "_quiz_submitted", "_quiz_score",
        "_grading", "_new_difficulty",
    ],
    "quiz": [
        SK_CURRENT_QUIZ, SK_QUIZ_ANSWERS,
        "_quiz_submitted", "_quiz_score",
        "_grading", "_new_difficulty",
    ],
    "doubts": [
        "_doubt_history", "_active_doubt_id",
    ],
    "dashboard": [
        "_study_goal", "_streak", "_quote",
    ],
    "feedback": [
        "_feedback_text",
    ],
}



def init_session(force: bool = False) -> None:
    """
    Initialise all session state keys with their default values.
    Safe to call multiple times — only sets keys that are missing
    unless force=True (which resets everything).

    Args:
        force : If True, reset ALL keys to defaults (full session reset).

    Call this at the top of app.py and every page file.
    """
    if force:
        for key in list(st.session_state.keys()):
            del st.session_state[key]

    for key, default in _DEFAULTS.items():
        if force or key not in st.session_state:
            # Deep-copy mutable defaults to avoid shared references
            st.session_state[key] = copy.deepcopy(default)

    # Set session start time once
    if st.session_state.get("_session_start") is None:
        st.session_state["_session_start"] = datetime.datetime.now()

    # Run migration in case of version mismatch
    _migrate_if_needed()


def ensure_key(key: str, default=None) -> None:
    """
    Ensure a single key exists in session state.
    Sets it to `default` if missing.
    """
    if key not in st.session_state:
        st.session_state[key] = copy.deepcopy(default)



def get_course() -> str | None:
    return st.session_state.get(SK_COURSE)


def get_syllabus() -> list | None:
    return st.session_state.get(SK_SYLLABUS)


def get_level() -> str:
    return st.session_state.get(SK_LEVEL, "Beginner")


def get_difficulty() -> str:
    return st.session_state.get(SK_DIFFICULTY, "Beginner")


def get_learning_path() -> list:
    return st.session_state.get(SK_LEARNING_PATH, [])


def get_current_topic() -> str | None:
    return st.session_state.get(SK_TOPIC)


def get_progress() -> dict:
    return st.session_state.get(SK_PROGRESS, {})


def get_chat_history() -> list:
    return st.session_state.get(SK_CHAT_HISTORY, [])


def get_current_quiz() -> list | None:
    return st.session_state.get(SK_CURRENT_QUIZ)


def get_quiz_answers() -> dict:
    return st.session_state.get(SK_QUIZ_ANSWERS, {})


def get_doubt_history() -> list:
    return st.session_state.get("_doubt_history", [])


def get_study_goal() -> str:
    return st.session_state.get("_study_goal", "")


def get_streak() -> int:
    return st.session_state.get("_streak", 1)


def get_session_minutes() -> int:
    start = st.session_state.get("_session_start")
    if start is None:
        return 0
    delta = datetime.datetime.now() - start
    return max(0, int(delta.total_seconds() / 60))


def get_topic_mastery(topic_name: str) -> int:
    """Return mastery % for a specific topic from the learning path."""
    path = get_learning_path()
    for t in path:
        if t.get("topic") == topic_name:
            return t.get("mastery", 0)
    return 0


def get_overall_progress_pct() -> int:
    """Return overall course completion % (mastered / total * 100)."""
    path = get_learning_path()
    if not path:
        return 0
    from config import MASTERY_THRESHOLD
    mastered = sum(1 for t in path if t.get("mastery", 0) >= MASTERY_THRESHOLD)
    return int((mastered / len(path)) * 100)


def get_next_topic_in_path() -> dict | None:
    """Return the first non-mastered topic dict from the learning path."""
    from config import MASTERY_THRESHOLD
    path = get_learning_path()
    return next((t for t in path if t.get("mastery", 0) < MASTERY_THRESHOLD), None)


def is_course_selected() -> bool:
    return bool(st.session_state.get(SK_COURSE))


def is_syllabus_loaded() -> bool:
    s = st.session_state.get(SK_SYLLABUS)
    return isinstance(s, list) and len(s) > 0


def is_path_ready() -> bool:
    p = st.session_state.get(SK_LEARNING_PATH)
    return isinstance(p, list) and len(p) > 0


def is_assessed() -> bool:
    """Return True if the student has completed or skipped the assessment."""
    return (
        bool(st.session_state.get("_assessment_submitted"))
        or bool(st.session_state.get("_assessment_skipped"))
    )



def set_course(course: str) -> None:
    st.session_state[SK_COURSE] = course


def set_syllabus(syllabus: list) -> None:
    st.session_state[SK_SYLLABUS] = syllabus


def set_level(level: str) -> None:
    if level in DIFFICULTY_LEVELS:
        st.session_state[SK_LEVEL] = level


def set_difficulty(difficulty: str) -> None:
    if difficulty in DIFFICULTY_LEVELS:
        st.session_state[SK_DIFFICULTY] = difficulty


def set_learning_path(path: list) -> None:
    st.session_state[SK_LEARNING_PATH] = path


def set_current_topic(topic: str | None) -> None:
    st.session_state[SK_TOPIC] = topic


def set_progress(progress: dict) -> None:
    st.session_state[SK_PROGRESS] = progress


def set_chat_history(history: list) -> None:
    st.session_state[SK_CHAT_HISTORY] = history


def append_chat_message(role: str, content: str) -> None:
    """Append a single message to the chat history."""
    history = get_chat_history()
    history.append({"role": role, "content": content})
    st.session_state[SK_CHAT_HISTORY] = history


def set_current_quiz(quiz: list | None) -> None:
    st.session_state[SK_CURRENT_QUIZ] = quiz


def set_quiz_answers(answers: dict) -> None:
    st.session_state[SK_QUIZ_ANSWERS] = answers


def set_study_goal(goal: str) -> None:
    st.session_state["_study_goal"] = goal


def set_streak(streak: int) -> None:
    st.session_state["_streak"] = max(0, streak)


def update_topic_mastery(topic_name: str, new_mastery: int) -> None:
    """
    Update mastery for a topic in the learning path AND in progress_data.

    Args:
        topic_name  : Topic to update.
        new_mastery : New mastery % (0–100).
    """
    from config import MASTERY_THRESHOLD

    # Update learning path
    path = get_learning_path()
    for t in path:
        if t.get("topic") == topic_name:
            t["mastery"] = max(0, min(100, new_mastery))
            t["status"]  = (
                "mastered"    if t["mastery"] >= MASTERY_THRESHOLD else
                "in_progress" if t["mastery"] > 0 else
                "not_started"
            )
            break
    st.session_state[SK_LEARNING_PATH] = path

    # Update progress data
    progress = get_progress()
    if topic_name not in progress:
        progress[topic_name] = {"attempts": [], "mastery": 0}
    progress[topic_name]["mastery"] = new_mastery
    st.session_state[SK_PROGRESS] = progress


def record_quiz_attempt(topic_name: str, score: int) -> None:
    """
    Record a quiz attempt score for a topic.

    Args:
        topic_name : Topic that was quizzed.
        score      : Score % (0–100).
    """
    progress = get_progress()
    if topic_name not in progress:
        progress[topic_name] = {"attempts": [], "mastery": 0}
    progress[topic_name]["attempts"].append(score)
    st.session_state[SK_PROGRESS] = progress


def add_doubt(doubt: dict) -> None:
    """Append a new doubt to the doubt history."""
    history = get_doubt_history()
    history.append(doubt)
    st.session_state["_doubt_history"] = history


def set_active_doubt(doubt_id: int | None) -> None:
    st.session_state["_active_doubt_id"] = doubt_id



def reset_all() -> None:
    """
    Full session reset — clears everything and reinitialises defaults.
    Use sparingly (e.g. "Start Over" button).
    """
    init_session(force=True)


def reset_section(section: str) -> None:
    """
    Reset a specific section of state to defaults.

    Args:
        section : One of "course", "assessment", "learning",
                  "quiz", "doubts", "dashboard", "feedback".

    Example:
        reset_section("quiz")  # clears current quiz without touching course/path
    """
    keys = _SECTION_KEYS.get(section, [])
    for key in keys:
        if key in _DEFAULTS:
            st.session_state[key] = copy.deepcopy(_DEFAULTS[key])


def reset_for_new_course() -> None:
    """
    Reset all course-dependent state when the student switches courses.
    Preserves dashboard preferences (streak, study goal).
    """
    reset_section("course")


def reset_for_new_topic(topic_name: str) -> None:
    """
    Reset learning state when the student switches to a new topic.
    Preserves course, syllabus, path, and progress.

    Args:
        topic_name : The new topic being switched to.
    """
    set_current_topic(topic_name)
    reset_section("learning")


def reset_quiz() -> None:
    """Clear the current quiz without touching anything else."""
    reset_section("quiz")


def reset_chat() -> None:
    """Clear the tutor chat history for the current topic."""
    st.session_state[SK_CHAT_HISTORY] = []


def reset_assessment() -> None:
    """
    Reset the assessment so the student can retake it.
    Also clears the learning path and progress since level may change.
    """
    reset_section("assessment")



def save_snapshot(label: str = "") -> None:
    """
    Save a snapshot of the current important state.
    Stored in the _snapshots list (max 5 snapshots kept).

    Args:
        label : Optional description of what this snapshot represents.
                e.g. "before_level_change", "before_reset"
    """
    snapshot = {
        "label":     label,
        "timestamp": datetime.datetime.now().isoformat(),
        "state":     {},
    }

    for key, value in st.session_state.items():
        if key not in _SNAPSHOT_EXCLUDE:
            try:
                snapshot["state"][key] = copy.deepcopy(value)
            except Exception:
                pass   # skip un-serialisable values

    snapshots = st.session_state.get("_snapshots", [])
    snapshots.append(snapshot)

    # Keep only the last 5 snapshots
    if len(snapshots) > 5:
        snapshots = snapshots[-5:]

    st.session_state["_snapshots"] = snapshots


def restore_snapshot(index: int = -1) -> bool:
    """
    Restore a previously saved snapshot.

    Args:
        index : Index into _snapshots list (-1 = most recent).

    Returns:
        True if restored successfully, False if no snapshots available.
    """
    snapshots = st.session_state.get("_snapshots", [])
    if not snapshots:
        return False

    try:
        snapshot = snapshots[index]
    except IndexError:
        return False

    for key, value in snapshot["state"].items():
        try:
            st.session_state[key] = copy.deepcopy(value)
        except Exception:
            pass

    return True


def get_snapshots() -> list[dict]:
    """
    Return the list of available snapshots with their labels and timestamps.

    Returns:
        List of {"label": str, "timestamp": str} dicts (no state data).
    """
    return [
        {"label": s.get("label", ""), "timestamp": s.get("timestamp", "")}
        for s in st.session_state.get("_snapshots", [])
    ]


def clear_snapshots() -> None:
    """Delete all saved snapshots."""
    st.session_state["_snapshots"] = []



def validate_state() -> dict:
    """
    Validate the current session state for completeness and correctness.
    Used to detect corrupted or incomplete state after page refresh.

    Returns:
        {
            "valid"   : bool,
            "errors"  : list of error strings,
            "warnings": list of warning strings,
        }
    """
    errors   = []
    warnings = []

    # Course checks
    course = st.session_state.get(SK_COURSE)
    if course is not None and not isinstance(course, str):
        errors.append(f"SK_COURSE is not a string: {type(course)}")

    # Syllabus checks
    syllabus = st.session_state.get(SK_SYLLABUS)
    if syllabus is not None:
        if not isinstance(syllabus, list):
            errors.append("SK_SYLLABUS is not a list.")
        elif syllabus:
            for i, unit in enumerate(syllabus):
                if not isinstance(unit, dict):
                    errors.append(f"Syllabus unit {i} is not a dict.")
                elif "unit" not in unit or "topics" not in unit:
                    errors.append(f"Syllabus unit {i} missing 'unit' or 'topics' keys.")

    # Level check
    level = st.session_state.get(SK_LEVEL, "Beginner")
    if level not in DIFFICULTY_LEVELS:
        errors.append(f"SK_LEVEL '{level}' is not a valid level.")

    # Learning path check
    path = st.session_state.get(SK_LEARNING_PATH, [])
    if not isinstance(path, list):
        errors.append("SK_LEARNING_PATH is not a list.")
    elif path:
        for i, t in enumerate(path[:3]):   # check first 3
            if not isinstance(t, dict):
                errors.append(f"Path item {i} is not a dict.")
            elif "topic" not in t or "unit" not in t:
                errors.append(f"Path item {i} missing 'topic' or 'unit'.")

    # Progress check
    progress = st.session_state.get(SK_PROGRESS, {})
    if not isinstance(progress, dict):
        errors.append("SK_PROGRESS is not a dict.")

    # Chat history check
    chat = st.session_state.get(SK_CHAT_HISTORY, [])
    if not isinstance(chat, list):
        errors.append("SK_CHAT_HISTORY is not a list.")

    # Warnings (non-fatal)
    if course and not syllabus:
        warnings.append("Course is selected but no syllabus is loaded.")
    if syllabus and not path:
        warnings.append("Syllabus is loaded but no learning path exists.")

    return {
        "valid":    len(errors) == 0,
        "errors":   errors,
        "warnings": warnings,
    }


def repair_state() -> list[str]:
    """
    Attempt to repair any invalid state detected by validate_state().
    Resets individual keys that are of the wrong type.

    Returns:
        List of repairs made.
    """
    repairs = []

    for key, default in _DEFAULTS.items():
        current = st.session_state.get(key)
        if current is None and default is not None:
            continue   # None is valid for optional fields
        if default is not None and not isinstance(current, type(default)):
            st.session_state[key] = copy.deepcopy(default)
            repairs.append(f"Reset '{key}' to default (was {type(current).__name__}).")

    return repairs



def _migrate_if_needed() -> None:
    """
    Check the state version and apply any necessary migrations.
    Called automatically by init_session().
    """
    current_version = st.session_state.get("_state_version", "0.0.0")

    if current_version == STATE_VERSION:
        return   # already up to date

    # Add any keys that didn't exist in the old schema
    if current_version == "0.0.0":
        new_keys_in_v1 = [
            "_assessment_skipped", "_new_difficulty",
            "_grading", "_active_doubt_id",
            "_ai_generated_syllabus",
        ]
        for key in new_keys_in_v1:
            if key not in st.session_state and key in _DEFAULTS:
                st.session_state[key] = copy.deepcopy(_DEFAULTS[key])

    # Update version marker
    st.session_state["_state_version"] = STATE_VERSION



def dump_state(exclude_large: bool = True) -> dict:
    """
    Dump the full session state as a plain dict for debugging.

    Args:
        exclude_large : If True, skip chat history and doubt history (can be large).

    Returns:
        Dict of all session state key-value pairs.
    """
    large_keys = {SK_CHAT_HISTORY, "_doubt_history", "_snapshots"}
    result     = {}

    for key, value in st.session_state.items():
        if exclude_large and key in large_keys:
            result[key] = f"[{len(value)} items — excluded]" if isinstance(value, list) else "[excluded]"
            continue
        try:
            result[key] = copy.deepcopy(value)
        except Exception:
            result[key] = f"[un-serialisable: {type(value).__name__}]"

    return result


def dump_state_json(exclude_large: bool = True) -> str:
    """
    Return the session state as a formatted JSON string.
    Useful for the export tab or a debug panel.
    """
    state = dump_state(exclude_large)
    # Make datetime objects serialisable
    for key, val in state.items():
        if isinstance(val, datetime.datetime):
            state[key] = val.isoformat()
    return json.dumps(state, indent=2, default=str)


def print_state_summary() -> str:
    """
    Return a compact one-line summary of the most important state keys.
    Useful for sidebar debug info.
    """
    course   = get_course() or "None"
    level    = get_level()
    topic    = get_current_topic() or "None"
    path_len = len(get_learning_path())
    pct      = get_overall_progress_pct()
    mins     = get_session_minutes()

    return (
        f"Course: {course} | Level: {level} | Topic: {topic} | "
        f"Path: {path_len} topics | Progress: {pct}% | Session: {mins}m"
    )