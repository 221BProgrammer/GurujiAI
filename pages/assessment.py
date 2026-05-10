"""
GuruAI - Step 3: Pre-Assessment
Generates a diagnostic quiz using llama3.2 to gauge the student's
current knowledge level, then maps the result to a difficulty tier
and saves a personalised learning path order.
"""

import json
import time
import streamlit as st

from config import (
    APP_ICON,
    SK_COURSE, SK_SYLLABUS, SK_LEVEL, SK_DIFFICULTY,
    SK_LEARNING_PATH, SK_PROGRESS, SK_CHAT_HISTORY,
    DIFFICULTY_LEVELS,
    MASTERY_THRESHOLD, PASS_THRESHOLD,
    DEFAULT_QUESTIONS_PER_QUIZ,
)
from core.llm_client import generate_json, is_ollama_running
from ui_helpers import load_global_css

st.set_page_config(
    page_title="Assessment · GuruAI",
    page_icon=APP_ICON,
    layout="wide",
)

load_global_css()


if not is_ollama_running():
    st.error("Ollama is not running. Start it with `ollama serve`.", icon="🔴")
    st.stop()

course = st.session_state.get(SK_COURSE)
if not course:
    st.warning("No course selected. Go to **Step 1 · Course Selection** first.", icon="⚠️")
    st.stop()

syllabus = st.session_state.get(SK_SYLLABUS)
if not syllabus:
    st.warning("No syllabus loaded. Go to **Step 2 · Syllabus Loader** first.", icon="⚠️")
    st.stop()



def build_topic_summary(syllabus: list[dict], max_topics: int = 12) -> str:
    """Flatten syllabus into a compact string for the prompt."""
    lines = []
    count = 0
    for unit in syllabus:
        for topic in unit["topics"]:
            lines.append(f"- {unit['unit']}: {topic}")
            count += 1
            if count >= max_topics:
                break
        if count >= max_topics:
            break
    return "\n".join(lines)


def generate_quiz(course: str, syllabus: list[dict], n: int = DEFAULT_QUESTIONS_PER_QUIZ) -> list[dict]:
    """
    Ask llama3 to produce n MCQ questions spanning beginner → advanced.
    Returns list of question dicts.
    """
    topic_summary = build_topic_summary(syllabus)
    system = (
        "You are an expert assessment designer. "
        "Respond ONLY with valid JSON — no explanation, no markdown fences."
    )
    prompt = f"""
Create a diagnostic quiz for: "{course}"

Topics covered in the syllabus:
{topic_summary}

Generate exactly {n} multiple-choice questions that span from beginner to advanced difficulty.
Distribute them: ~{n//3} beginner, ~{n//3} intermediate, ~{n//3} advanced.

Return a JSON array like this:
[
  {{
    "id": 1,
    "difficulty": "beginner",
    "topic": "Variables & Data Types",
    "question": "What is the output of: print(type(42))?",
    "options": ["<class 'str'>", "<class 'int'>", "<class 'float'>", "<class 'bool'>"],
    "answer": "<class 'int'>",
    "explanation": "42 is an integer literal, so type() returns <class 'int'>."
  }}
]

Rules:
- Every question must have exactly 4 options.
- The "answer" field must exactly match one of the options.
- "difficulty" must be one of: beginner, intermediate, advanced.
- Questions should be unambiguous and factual.
- No trick questions.
- Spread questions across different topics in the syllabus.
"""
    try:
        result = generate_json(prompt, system_prompt=system)
        if isinstance(result, list) and len(result) > 0:
            # Validate each question has required keys
            valid = []
            for q in result:
                if all(k in q for k in ["question", "options", "answer", "explanation"]):
                    if len(q["options"]) == 4 and q["answer"] in q["options"]:
                        q.setdefault("id", len(valid) + 1)
                        q.setdefault("difficulty", "intermediate")
                        q.setdefault("topic", course)
                        valid.append(q)
            if valid:
                return valid[:n]
    except Exception as e:
        st.warning(f"Quiz generation issue: {e}")
    return []


def score_to_level(correct: int, total: int) -> str:
    """Map percentage score to a difficulty level."""
    if total == 0:
        return "Beginner"
    pct = (correct / total) * 100
    if pct >= 85:
        return "Expert"
    elif pct >= 70:
        return "Advanced"
    elif pct >= 50:
        return "Intermediate"
    elif pct >= 30:
        return "Elementary"
    else:
        return "Beginner"


def build_learning_path(syllabus: list[dict], level: str) -> list[dict]:
    """
    Build an ordered flat list of topics with initial mastery = 0.
    Beginner → starts from the very first topic.
    Advanced → can skip early units.
    """
    all_topics = []
    for unit in syllabus:
        for topic in unit["topics"]:
            all_topics.append({
                "unit":    unit["unit"],
                "topic":   topic,
                "mastery": 0,
                "status":  "not_started",  # not_started | in_progress | mastered
            })

    # For higher levels, mark early topics as pre-mastered
    skip_map = {
        "Beginner":     0,
        "Elementary":   0,
        "Intermediate": max(0, len(all_topics) // 5),
        "Advanced":     max(0, len(all_topics) // 3),
        "Expert":       max(0, len(all_topics) // 2),
    }
    skip_n = skip_map.get(level, 0)
    for i in range(skip_n):
        all_topics[i]["mastery"] = 100
        all_topics[i]["status"]  = "mastered"

    return all_topics


def level_color(level: str) -> str:
    return {
        "Beginner":     "#888780",
        "Elementary":   "#378ADD",
        "Intermediate": "#1D9E75",
        "Advanced":     "#BA7517",
        "Expert":       "#D85A30",
    }.get(level, "#888780")


def level_bg(level: str) -> str:
    return {
        "Beginner":     "rgba(136,135,128,0.12)",
        "Elementary":   "rgba(55,138,221,0.12)",
        "Intermediate": "rgba(29,158,117,0.12)",
        "Advanced":     "rgba(186,117,23,0.12)",
        "Expert":       "rgba(216,90,48,0.12)",
    }.get(level, "rgba(136,135,128,0.12)")


_KEY_QUIZ       = "_assessment_quiz"
_KEY_ANSWERS    = "_assessment_answers"
_KEY_SUBMITTED  = "_assessment_submitted"
_KEY_SCORE      = "_assessment_score"
_KEY_SKIP       = "_assessment_skipped"


st.markdown('<span class="step-badge">STEP 3 OF 5</span>', unsafe_allow_html=True)
st.title("Pre-Assessment Quiz")
st.caption(
    f"A short diagnostic quiz on **{course}** to find your level. "
    "This helps GuruAI personalise your learning path."
)
st.divider()

existing_level = st.session_state.get(SK_LEVEL)
existing_path  = st.session_state.get(SK_LEARNING_PATH)

if existing_level and existing_level != "Beginner" and existing_path:
    st.success(
        f"You've already been assessed as **{existing_level}**. "
        "Your learning path is ready.",
        icon="✅",
    )
    col_redo, col_cont = st.columns([1, 2])
    with col_redo:
        if st.button("🔄 Retake Assessment", type="secondary"):
            for k in [_KEY_QUIZ, _KEY_ANSWERS, _KEY_SUBMITTED, _KEY_SCORE, _KEY_SKIP]:
                st.session_state.pop(k, None)
            st.session_state[SK_LEVEL]         = "Beginner"
            st.session_state[SK_DIFFICULTY]    = "Beginner"
            st.session_state[SK_LEARNING_PATH] = []
            st.session_state[SK_PROGRESS]      = {}
            st.rerun()
    with col_cont:
        st.info("Head to **Step 4 · Learning Path** in the sidebar to begin.", icon="👈")
    st.stop()


with st.expander("⚡ Skip assessment and set level manually"):
    manual_level = st.selectbox(
        "I already know my level:",
        DIFFICULTY_LEVELS,
        index=0,
        key="manual_level_select",
    )
    if st.button("Set level and continue →", key="skip_btn"):
        path = build_learning_path(syllabus, manual_level)
        st.session_state[SK_LEVEL]         = manual_level
        st.session_state[SK_DIFFICULTY]    = manual_level
        st.session_state[SK_LEARNING_PATH] = path
        st.session_state[SK_PROGRESS]      = {}
        st.session_state[SK_CHAT_HISTORY]  = []
        st.session_state[_KEY_SKIP]        = True
        st.success(
            f"Level set to **{manual_level}**. Head to **Step 4 · Learning Path** in the sidebar.",
            icon="✅",
        )
        st.rerun()

st.divider()

quiz = st.session_state.get(_KEY_QUIZ)

if not quiz:
    st.markdown(
        f"**{DEFAULT_QUESTIONS_PER_QUIZ} multiple-choice questions** covering different difficulty levels. "
        "Answer all of them and submit to get your personalised learning path."
    )
    col_gen, _ = st.columns([1, 2])
    with col_gen:
        if st.button("🚀 Generate My Quiz", type="primary", use_container_width=True):
            with st.spinner("llama3.2 is crafting your diagnostic quiz..."):
                quiz = generate_quiz(course, syllabus, DEFAULT_QUESTIONS_PER_QUIZ)
            if quiz:
                st.session_state[_KEY_QUIZ]      = quiz
                st.session_state[_KEY_ANSWERS]   = {}
                st.session_state[_KEY_SUBMITTED] = False
                st.rerun()
            else:
                st.error(
                    "Quiz generation failed. Make sure Ollama is running and llama3.2 is available.",
                    icon="❌",
                )
    st.stop()


quiz            = st.session_state[_KEY_QUIZ]
answers         = st.session_state.get(_KEY_ANSWERS, {})
is_submitted    = st.session_state.get(_KEY_SUBMITTED, False)

if not is_submitted:
    st.markdown(f"### Answer all {len(quiz)} questions below")
    st.caption("Select one option per question, then hit **Submit** at the bottom.")

    with st.form("assessment_form"):
        for q in quiz:
            qid        = str(q["id"])
            difficulty = q.get("difficulty", "intermediate")
            topic      = q.get("topic", "")

            diff_icons = {"beginner": "🟢", "intermediate": "🟡", "advanced": "🔴"}
            diff_icon  = diff_icons.get(difficulty.lower(), "⚪")

            # Render the card header (meta info) as HTML
            st.markdown(
                f"<div class='q-card'>"
                f"<div class='q-number'>Q{q['id']} · {diff_icon} {difficulty.upper()} · {topic}</div>"
                f"</div>",
                unsafe_allow_html=True,
            )
            # Render the question text via st.markdown so code blocks
            # (triple backticks) are correctly syntax-highlighted
            st.markdown(q["question"])

            choice = st.radio(
                label=f"q_{qid}",
                options=q["options"],
                index=None,
                label_visibility="collapsed",
                key=f"radio_{qid}",
            )
            if choice:
                answers[qid] = choice
                st.session_state[_KEY_ANSWERS] = answers

            st.markdown("---")

        submitted = st.form_submit_button(
            "✅ Submit Assessment",
            type="primary",
            use_container_width=True,
        )

    if submitted:
        unanswered = [q["id"] for q in quiz if str(q["id"]) not in answers]
        if unanswered:
            st.warning(
                f"Please answer all questions. Missing: Q{', Q'.join(str(i) for i in unanswered)}",
                icon="⚠️",
            )
        else:
            # Score it
            correct = sum(
                1 for q in quiz
                if answers.get(str(q["id"])) == q["answer"]
            )
            st.session_state[_KEY_SCORE]     = correct
            st.session_state[_KEY_SUBMITTED] = True
            st.rerun()


else:
    correct   = st.session_state.get(_KEY_SCORE, 0)
    total     = len(quiz)
    pct       = int((correct / total) * 100) if total else 0
    level     = score_to_level(correct, total)
    lc        = level_color(level)
    lb        = level_bg(level)

    # Save to session
    if not st.session_state.get(SK_LEARNING_PATH):
        path = build_learning_path(syllabus, level)
        st.session_state[SK_LEVEL]         = level
        st.session_state[SK_DIFFICULTY]    = level
        st.session_state[SK_LEARNING_PATH] = path
        st.session_state[SK_PROGRESS]      = {}
        st.session_state[SK_CHAT_HISTORY]  = []

    st.markdown("## 🎉 Assessment Complete!")
    col_score, col_level, col_next = st.columns(3)

    with col_score:
        st.metric("Score", f"{correct} / {total}", f"{pct}%")
        st.markdown(
            f"<div class='result-bar-wrap'>"
            f"<div class='result-bar-fill' style='width:{pct}%; background:{lc};'></div>"
            f"</div>",
            unsafe_allow_html=True,
        )

    with col_level:
        st.markdown("**Your Level**")
        st.markdown(
            f"<span class='level-badge' style='background:{lb}; color:{lc};'>"
            f"{level}"
            f"</span>",
            unsafe_allow_html=True,
        )
        path     = st.session_state.get(SK_LEARNING_PATH, [])
        mastered = sum(1 for t in path if t["status"] == "mastered")
        if mastered:
            st.caption(f"✅ {mastered} early topics pre-mastered based on your score.")

    with col_next:
        st.markdown("**Next Step**")
        st.info("Head to **Step 4 · Learning Path** in the sidebar to begin your personalised journey.", icon="👈")
        if st.button("🔄 Retake Quiz", type="secondary"):
            for k in [_KEY_QUIZ, _KEY_ANSWERS, _KEY_SUBMITTED, _KEY_SCORE]:
                st.session_state.pop(k, None)
            st.session_state[SK_LEVEL]         = "Beginner"
            st.session_state[SK_DIFFICULTY]    = "Beginner"
            st.session_state[SK_LEARNING_PATH] = []
            st.rerun()

    st.divider()

    st.markdown("### 📋 Answer Review")
    st.caption("See which questions you got right and the explanations.")

    for q in quiz:
        qid         = str(q["id"])
        user_ans    = answers.get(qid, "—")
        correct_ans = q["answer"]
        is_correct  = (user_ans == correct_ans)
        icon        = "✅" if is_correct else "❌"

        diff_icons = {"beginner": "🟢", "intermediate": "🟡", "advanced": "🔴"}
        diff_icon  = diff_icons.get(q.get("difficulty", "").lower(), "⚪")

        with st.expander(f"{icon} Q{q['id']} · {diff_icon} {q.get('difficulty','').upper()} — {q['question'][:80]}..."):
            st.markdown(f"**Question:** {q['question']}")
            st.markdown("**Options:**")
            for opt in q["options"]:
                if opt == correct_ans:
                    st.markdown(f"  ✅ **{opt}** ← correct answer")
                elif opt == user_ans and not is_correct:
                    st.markdown(f"  ❌ ~~{opt}~~ ← your answer")
                else:
                    st.markdown(f"  · {opt}")
            st.markdown(f"**Explanation:** {q.get('explanation', 'No explanation provided.')}")


with st.sidebar:
    st.markdown("### 🎯 Assessment")
    level = st.session_state.get(SK_LEVEL, "Not assessed")
    if st.session_state.get(_KEY_SUBMITTED) or st.session_state.get(_KEY_SKIP):
        lc = level_color(level)
        lb = level_bg(level)
        st.markdown(
            f"**Level:** <span class='level-badge' style='background:{lb}; color:{lc}; font-size:0.75rem; padding:2px 10px; border-radius:20px;'>{level}</span>",
            unsafe_allow_html=True,
        )
        path = st.session_state.get(SK_LEARNING_PATH, [])
        total_t   = len(path)
        mastered  = sum(1 for t in path if t["status"] == "mastered")
        remaining = total_t - mastered
        st.caption(f"{total_t} topics total · {remaining} to learn")
    else:
        st.caption(f"Course: **{course}**")
        st.caption("Take the quiz to detect your level.")