"""
GuruAI - Main Entry Point
Run with: streamlit run app.py
"""

import os
import streamlit as st
from config import APP_NAME, APP_TAGLINE, APP_ICON, SK_PROGRESS, SK_CHAT_HISTORY
from core.llm_client import is_ollama_running, is_model_available
from ui_helpers import load_global_css

st.set_page_config(
    page_title=APP_NAME,
    page_icon=APP_ICON,
    layout="wide",
    initial_sidebar_state="expanded",
)


load_global_css()


defaults = {
    SK_PROGRESS:          {},
    SK_CHAT_HISTORY:      [],
    "selected_course":    None,
    "selected_topic":     None,
    "parsed_syllabus":    None,
    "student_level":      "Beginner",
    "learning_path":      [],
    "current_quiz":       None,
    "quiz_answers":       {},
    "current_difficulty": "Beginner",
}
for key, val in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = val


with st.sidebar:
    st.markdown(
        f"<h2 style='margin-bottom:0'>{APP_ICON} {APP_NAME}</h2>",
        unsafe_allow_html=True,
    )
    st.caption(APP_TAGLINE)
    st.divider()

    # Ollama status
    if is_ollama_running():
        if is_model_available():
            st.success("🟢 llama3 ready", icon="✅")
        else:
            st.warning(
                "⚠️ Ollama running but llama3 not found.  \n"
                "Run: `ollama pull llama3`"
            )
    else:
        st.error(
            "🔴 Ollama not running.  \n"
            "Start with: `ollama serve`"
        )

    st.divider()

    # Quick progress summary
    progress = st.session_state.get(SK_PROGRESS, {})
    if progress:
        st.markdown("**📈 Your Progress**")
        mastered = sum(1 for v in progress.values() if v.get("mastery", 0) >= 80)
        total    = len(progress)
        st.metric("Topics Mastered", f"{mastered}/{total}")
        st.progress(mastered / total if total else 0)
    else:
        st.info("Go to **Course Selection** to begin! 🌸")

    st.divider()
    if st.button("🔄 Reset Session", use_container_width=True):
        for key in defaults:
            st.session_state[key] = defaults[key]
        st.rerun()



# Hero section
st.markdown(
    f"""
    <div class="welcome-banner" style="padding:2.2rem 2.5rem; margin-bottom:1.5rem">
        <div style="font-size:2.8rem; margin-bottom:0.3rem">{APP_ICON}</div>
        <div style="font-size:2rem; font-weight:800; letter-spacing:-0.02em">
            Welcome to {APP_NAME}
        </div>
        <div style="font-size:1rem; opacity:0.65; margin-top:0.4rem">
            {APP_TAGLINE} — powered by <strong>llama3</strong> running locally on your laptop
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# Decorative nature strip
st.markdown(
    """
    <div style="text-align:center; font-size:1.5rem; opacity:0.30;
                letter-spacing:0.6rem; margin:0.2rem 0 1.5rem">
        🌸 🍃 ✨ 📖 🌿 🎋 🌸
    </div>
    """,
    unsafe_allow_html=True,
)

# Step cards
st.markdown("### 🗺️ Your Learning Journey")
steps = [
    ("1️⃣", "Course Selection",    "Pick your subject",          "#7c6fa0"),
    ("2️⃣", "Syllabus Loader",     "Load your curriculum",       "#e8927c"),
    ("3️⃣", "Assessment",          "Discover your level",        "#6aab88"),
    ("4️⃣", "Interactive Learning","Chat with your AI tutor",    "#6a9abf"),
    ("5️⃣", "Progress Tracker",    "Track mastery & growth",     "#e8c97a"),
]

cols = st.columns(5)
for col, (icon, title, desc, color) in zip(cols, steps):
    with col:
        st.markdown(
            f"""
            <div class="qa-card" style="
                text-align:center; padding:1.4rem 0.8rem;
                height:140px; display:flex; flex-direction:column;
                align-items:center; justify-content:center; gap:6px;">
                <div style="font-size:1.8rem">{icon}</div>
                <div style="font-size:0.82rem; font-weight:700;
                            color:{color}">{title}</div>
                <div style="font-size:0.70rem; opacity:0.55">{desc}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

st.divider()

# Feature highlights
col_a, col_b, col_c = st.columns(3)

with col_a:
    st.markdown(
        """
        <div class="stat-card" style="padding:1.4rem">
            <div style="font-size:1.8rem; margin-bottom:0.5rem">🔒</div>
            <div style="font-weight:700; margin-bottom:0.3rem">100% Private</div>
            <div style="font-size:0.82rem; opacity:0.60">
                Everything runs locally on your laptop via Ollama.
                No data leaves your machine. No API costs.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

with col_b:
    st.markdown(
        """
        <div class="stat-card" style="padding:1.4rem">
            <div style="font-size:1.8rem; margin-bottom:0.5rem">🎯</div>
            <div style="font-weight:700; margin-bottom:0.3rem">Fully Personalised</div>
            <div style="font-size:0.82rem; opacity:0.60">
                Adaptive difficulty, personalised learning paths,
                and AI feedback tuned to your exact level.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

with col_c:
    st.markdown(
        """
        <div class="stat-card" style="padding:1.4rem">
            <div style="font-size:1.8rem; margin-bottom:0.5rem">📚</div>
            <div style="font-weight:700; margin-bottom:0.3rem">Any Subject</div>
            <div style="font-size:0.82rem; opacity:0.60">
                School, competitive exams, programming, professional
                certifications, or hobbies — upload any syllabus.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

st.markdown("<br>", unsafe_allow_html=True)

# Closing CTA
st.markdown(
    """
    <div style="text-align:center; padding:1rem 0; opacity:0.55; font-size:0.9rem">
        👈 &nbsp; Use the sidebar to navigate &nbsp; · &nbsp;
        Start with <strong>Course Selection</strong> &nbsp; 🌸
    </div>
    """,
    unsafe_allow_html=True,
)