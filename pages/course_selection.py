"""
GuruAI - Step 1: Course Selection
Student picks a category and specific course/subject to study.
"""

import streamlit as st
from config import (
    APP_ICON, COURSES,
    SK_COURSE, SK_TOPIC, SK_SYLLABUS,
    SK_LEARNING_PATH, SK_CHAT_HISTORY,
    SK_PROGRESS, SK_LEVEL, SK_DIFFICULTY,
)
from core.llm_client import is_ollama_running, is_model_available
from ui_helpers import load_global_css

st.set_page_config(
    page_title="Course Selection · GuruAI",
    page_icon=APP_ICON,
    layout="wide",
)

load_global_css()


def reset_downstream():
    """Clear everything that depends on course choice."""
    for key in [SK_SYLLABUS, SK_LEARNING_PATH, SK_CHAT_HISTORY,
                SK_PROGRESS, SK_LEVEL, SK_DIFFICULTY]:
        if key in st.session_state:
            del st.session_state[key]
    st.session_state[SK_PROGRESS] = {}
    st.session_state[SK_CHAT_HISTORY] = []
    st.session_state[SK_LEVEL] = "Beginner"
    st.session_state[SK_DIFFICULTY] = "Beginner"


if not is_ollama_running():
    st.error(
        "**Ollama is not running.** Start it with `ollama serve` in your terminal, "
        "then refresh this page.",
        icon="🔴",
    )
    st.stop()

if not is_model_available():
    st.warning(
        "**llama3.2 not found.** Pull it with `ollama pull llama3.2` in your terminal.",
        icon="⚠️",
    )
    st.stop()

st.markdown(
    '<div class="step-header">'
    '<span class="step-badge">STEP 1 OF 5</span>'
    '</div>',
    unsafe_allow_html=True,
)
st.title("What do you want to learn?")
st.caption("Choose a category, then pick your specific course or subject.")
st.divider()

category_list = list(COURSES.keys())
current_category = st.session_state.get("_selected_category", None)

cols = st.columns(len(category_list))

for i, (col, category) in enumerate(zip(cols, category_list)):
    # Parse icon + label from the key e.g. "🏫 School Education"
    parts = category.split(" ", 1)
    icon  = parts[0]
    label = parts[1] if len(parts) > 1 else category

    is_selected = (current_category == category)
    card_class  = "category-card selected" if is_selected else "category-card"

    with col:
        st.markdown(
            f'<div class="{card_class}">'
            f'<div class="category-icon">{icon}</div>'
            f'<div class="category-label">{label}</div>'
            f'</div>',
            unsafe_allow_html=True,
        )
        if st.button(
            "Select" if not is_selected else "✓ Selected",
            key=f"cat_{i}",
            use_container_width=True,
            type="primary" if is_selected else "secondary",
        ):
            st.session_state["_selected_category"] = category
            # Clear previously chosen course/topic when category changes
            st.session_state[SK_COURSE] = None
            st.session_state[SK_TOPIC]  = None
            reset_downstream()
            st.rerun()

st.divider()

if not current_category:
    st.info("👆 Select a category above to see available courses.", icon="ℹ️")
    st.stop()

st.subheader(f"Courses in **{current_category}**")

courses_in_category = COURSES[current_category]
current_course      = st.session_state.get(SK_COURSE)

# Render courses as pill-style buttons in a flowing grid (4 per row)
cols_per_row = 4
rows = [
    courses_in_category[i : i + cols_per_row]
    for i in range(0, len(courses_in_category), cols_per_row)
]

for row in rows:
    row_cols = st.columns(cols_per_row)
    for col, course in zip(row_cols, row):
        with col:
            is_active = (current_course == course)
            if st.button(
                f"✓  {course}" if is_active else course,
                key=f"course_{course}",
                use_container_width=True,
                type="primary" if is_active else "secondary",
            ):
                if current_course != course:
                    st.session_state[SK_COURSE] = course
                    st.session_state[SK_TOPIC]  = None
                    reset_downstream()
                    st.rerun()

st.divider()

selected_course = st.session_state.get(SK_COURSE)

if not selected_course:
    st.info("👆 Pick a course to continue.", icon="ℹ️")
    st.stop()

# Summary card
col_info, col_btn = st.columns([3, 1])

with col_info:
    st.success(
        f"**Ready to learn:** {selected_course}\n\n"
        f"Category: {current_category}",
        icon="🎓",
    )

with col_btn:
    st.markdown("<br>", unsafe_allow_html=True)
    if st.button(
        "Continue to Syllabus →",
        type="primary",
        use_container_width=True,
    ):
        # Persist selection and navigate hint
        st.session_state[SK_COURSE] = selected_course
        st.success(
            "Course saved! Head to **Step 2 · Syllabus Loader** in the sidebar.",
            icon="✅",
        )

with st.sidebar:
    st.markdown("### 🎯 Your Selection")
    if selected_course:
        st.markdown(f"**Category:** {current_category}")
        st.markdown(f"**Course:** {selected_course}")
        st.divider()
        st.caption("Continue to Step 2 to load your syllabus.")
    else:
        st.caption("Nothing selected yet.")