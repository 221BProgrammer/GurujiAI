"""
GuruAI - Step 4: Personalized Learning Path
Visualizes the student's full learning roadmap, shows mastery progress
per topic, lets them pick the next topic to study, and provides an
AI-generated study plan using llama3.2.
"""

import streamlit as st
import plotly.graph_objects as go
import plotly.express as px
import pandas as pd

from config import (
    APP_ICON,
    SK_COURSE, SK_SYLLABUS, SK_LEVEL, SK_DIFFICULTY,
    SK_LEARNING_PATH, SK_PROGRESS, SK_CHAT_HISTORY,
    SK_TOPIC,
    DIFFICULTY_LEVELS, MASTERY_THRESHOLD,
)
from core.llm_client import chat, is_ollama_running
from ui_helpers import load_global_css

st.set_page_config(
    page_title="Learning Path · GuruAI",
    page_icon=APP_ICON,
    layout="wide",
)

load_global_css()


if not is_ollama_running():
    st.error("Ollama is not running. Start it with `ollama serve`.", icon="🔴")
    st.stop()

course  = st.session_state.get(SK_COURSE)
syllabus = st.session_state.get(SK_SYLLABUS)
level   = st.session_state.get(SK_LEVEL, "Beginner")
path    = st.session_state.get(SK_LEARNING_PATH, [])

if not course:
    st.warning("No course selected. Go to **Step 1 · Course Selection** first.", icon="⚠️")
    st.stop()
if not syllabus:
    st.warning("No syllabus loaded. Go to **Step 2 · Syllabus Loader** first.", icon="⚠️")
    st.stop()
if not path:
    st.warning("No learning path yet. Complete **Step 3 · Assessment** first.", icon="⚠️")
    st.stop()



def mastery_color(mastery: int) -> str:
    if mastery >= MASTERY_THRESHOLD:
        return "#1D9E75"
    elif mastery >= 50:
        return "#BA7517"
    elif mastery > 0:
        return "#378ADD"
    return "#888780"


def mastery_label(mastery: int) -> str:
    if mastery >= MASTERY_THRESHOLD:
        return "Mastered"
    elif mastery >= 50:
        return f"{mastery}%"
    elif mastery > 0:
        return f"{mastery}%"
    return "Not started"


def status_icon(topic: dict) -> str:
    if topic["status"] == "mastered":
        return "✅"
    elif topic["status"] == "in_progress":
        return "📖"
    elif topic.get("mastery", 0) > 0:
        return "🔄"
    return "⭕"


def get_next_topic_index(path: list[dict]) -> int:
    """Return index of the first non-mastered topic."""
    for i, t in enumerate(path):
        if t["status"] != "mastered":
            return i
    return len(path) - 1


def overall_stats(path: list[dict]) -> dict:
    total    = len(path)
    mastered = sum(1 for t in path if t["status"] == "mastered")
    in_prog  = sum(1 for t in path if t["status"] == "in_progress")
    avg_mas  = int(sum(t.get("mastery", 0) for t in path) / total) if total else 0
    return {
        "total":    total,
        "mastered": mastered,
        "in_prog":  in_prog,
        "remaining": total - mastered,
        "avg_mastery": avg_mas,
        "pct_done":  int((mastered / total) * 100) if total else 0,
    }


def generate_study_plan(course: str, level: str, path: list[dict]) -> str:
    """Ask llama3.2 for a weekly study plan based on remaining topics."""
    remaining = [t for t in path if t["status"] != "mastered"][:10]
    topics_str = "\n".join(f"- {t['unit']}: {t['topic']}" for t in remaining)
    messages = [
        {
            "role": "user",
            "content": (
                f"I am learning {course} at {level} level. "
                f"Here are my remaining topics:\n{topics_str}\n\n"
                "Please create a practical 2-week study plan for these topics. "
                "Format it as Day 1, Day 2, etc. with specific tasks. "
                "Keep it concise and motivating. "
                "Include tips for each topic where helpful."
            ),
        }
    ]
    system = (
        "You are GuruAI, a friendly and encouraging AI tutor. "
        "Give practical, actionable study plans. Be concise but warm."
    )
    try:
        return chat(messages, system_prompt=system)
    except Exception as e:
        return f"Could not generate study plan: {e}"


def build_progress_chart(path: list[dict]) -> go.Figure:
    """Horizontal bar chart of mastery per topic (top 15)."""
    display = path[:15]
    labels  = [f"{t['topic'][:30]}..." if len(t['topic']) > 30 else t['topic'] for t in display]
    mastery = [t.get("mastery", 0) for t in display]
    colors  = [mastery_color(m) for m in mastery]

    fig = go.Figure(go.Bar(
        x=mastery,
        y=labels,
        orientation="h",
        marker_color=colors,
        text=[f"{m}%" for m in mastery],
        textposition="outside",
        cliponaxis=False,
    ))
    fig.update_layout(
        xaxis=dict(range=[0, 110], showgrid=False, showticklabels=False),
        yaxis=dict(autorange="reversed", tickfont=dict(size=11)),
        margin=dict(l=10, r=60, t=10, b=10),
        height=max(250, len(display) * 32),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        showlegend=False,
        font=dict(size=11),
    )
    return fig


def build_unit_donut(path: list[dict], syllabus: list[dict]) -> go.Figure:
    """Donut chart showing mastered vs in-progress vs not started per unit."""
    unit_stats = {}
    for t in path:
        u = t["unit"]
        if u not in unit_stats:
            unit_stats[u] = {"mastered": 0, "in_progress": 0, "not_started": 0}
        unit_stats[u][t["status"]] += 1

    labels = []
    values = []
    colors = []
    color_map = {
        "mastered":    "#1D9E75",
        "in_progress": "#378ADD",
        "not_started": "#D3D1C7",
    }
    for unit, stats in unit_stats.items():
        for status, count in stats.items():
            if count > 0:
                short = unit[:18] + "…" if len(unit) > 18 else unit
                labels.append(f"{short} ({status.replace('_',' ')})")
                values.append(count)
                colors.append(color_map[status])

    fig = go.Figure(go.Pie(
        labels=labels,
        values=values,
        hole=0.55,
        marker_colors=colors,
        textinfo="none",
        hovertemplate="%{label}: %{value} topics<extra></extra>",
    ))
    fig.update_layout(
        margin=dict(l=10, r=10, t=10, b=10),
        height=260,
        paper_bgcolor="rgba(0,0,0,0)",
        showlegend=False,
        font=dict(size=11),
    )
    return fig


st.markdown('<span class="step-badge">STEP 4 OF 5</span>', unsafe_allow_html=True)
st.title("Your Learning Path")

level_colors = {
    "Beginner": "#888780", "Elementary": "#378ADD",
    "Intermediate": "#1D9E75", "Advanced": "#BA7517", "Expert": "#D85A30",
}
lc = level_colors.get(level, "#888780")
st.markdown(
    f"**{course}** · Level: "
    f"<span style='background:rgba(0,0,0,0.06); color:{lc}; "
    f"font-weight:600; padding:2px 10px; border-radius:20px; font-size:0.85rem;'>"
    f"{level}</span>",
    unsafe_allow_html=True,
)
st.divider()

stats = overall_stats(path)

c1, c2, c3, c4, c5 = st.columns(5)
with c1:
    st.markdown(
        f"<div class='stat-card'><div class='stat-number'>{stats['total']}</div>"
        f"<div class='stat-label'>Total Topics</div></div>",
        unsafe_allow_html=True,
    )
with c2:
    st.markdown(
        f"<div class='stat-card'><div class='stat-number' style='color:#1D9E75'>{stats['mastered']}</div>"
        f"<div class='stat-label'>Mastered</div></div>",
        unsafe_allow_html=True,
    )
with c3:
    st.markdown(
        f"<div class='stat-card'><div class='stat-number' style='color:#378ADD'>{stats['in_prog']}</div>"
        f"<div class='stat-label'>In Progress</div></div>",
        unsafe_allow_html=True,
    )
with c4:
    st.markdown(
        f"<div class='stat-card'><div class='stat-number' style='color:#BA7517'>{stats['remaining']}</div>"
        f"<div class='stat-label'>Remaining</div></div>",
        unsafe_allow_html=True,
    )
with c5:
    st.markdown(
        f"<div class='stat-card'><div class='stat-number' style='color:{lc}'>{stats['pct_done']}%</div>"
        f"<div class='stat-label'>Complete</div></div>",
        unsafe_allow_html=True,
    )

# Overall progress bar
st.markdown("<br>", unsafe_allow_html=True)
st.progress(stats["pct_done"] / 100, text=f"Overall progress: {stats['pct_done']}% complete")

st.divider()

col_path, col_charts = st.columns([3, 2], gap="large")

with col_path:
    st.subheader("📋 Topic Roadmap")

    next_idx        = get_next_topic_index(path)
    current_unit    = None
    selected_topic  = st.session_state.get(SK_TOPIC)

    for i, topic in enumerate(path):
        # Unit section header
        if topic["unit"] != current_unit:
            current_unit = topic["unit"]
            st.markdown(
                f"<div class='unit-header'>{current_unit}</div>",
                unsafe_allow_html=True,
            )

        mastery = topic.get("mastery", 0)
        status  = topic["status"]
        icon    = status_icon(topic)
        mc      = mastery_color(mastery)
        ml      = mastery_label(mastery)

        is_next     = (i == next_idx)
        is_active   = (selected_topic == topic["topic"])
        row_class   = "topic-row"
        if status == "mastered":
            row_class += " mastered"
        elif is_active or is_next:
            row_class += " active"

        # Render topic row
        col_row, col_btn = st.columns([5, 1])
        with col_row:
            badge_style = (
                f"background: {mc}22; color: {mc};"
                if mastery > 0
                else "background: rgba(128,128,128,0.1); color: #888780;"
            )
            next_tag = " 👈 <em style='font-size:0.7rem; color:#7F77DD;'>Next up</em>" if is_next else ""
            st.markdown(
                f"<div class='{row_class}'>"
                f"  <span class='topic-status-icon'>{icon}</span>"
                f"  <span class='topic-name'>{topic['topic']}{next_tag}</span>"
                f"  <span class='mastery-pill' style='{badge_style}'>{ml}</span>"
                f"</div>",
                unsafe_allow_html=True,
            )
        with col_btn:
            if status != "mastered":
                if st.button(
                    "Study",
                    key=f"study_{i}",
                    type="primary" if is_next else "secondary",
                    use_container_width=True,
                ):
                    # Mark as in_progress if not started
                    if path[i]["status"] == "not_started":
                        path[i]["status"] = "in_progress"
                    st.session_state[SK_LEARNING_PATH] = path
                    st.session_state[SK_TOPIC]         = topic["topic"]
                    st.success(
                        f"Topic set to **{topic['topic']}**. "
                        "Head to **Step 5 · Interactive Learning** to study it!",
                        icon="📖",
                    )
            else:
                st.markdown(
                    "<div style='text-align:center; font-size:1rem; padding:4px 0;'>✅</div>",
                    unsafe_allow_html=True,
                )

with col_charts:

    st.subheader("📊 Mastery Overview")
    if any(t.get("mastery", 0) > 0 for t in path):
        fig_bar = build_progress_chart(path)
        st.plotly_chart(fig_bar, use_container_width=True, config={"displayModeBar": False})
    else:
        st.info("No mastery data yet — complete some topics to see your progress.", icon="📈")

    st.subheader("🍩 Unit Breakdown")
    fig_donut = build_unit_donut(path, syllabus)
    st.plotly_chart(fig_donut, use_container_width=True, config={"displayModeBar": False})

    # Legend
    legend_items = [
        ("#1D9E75", "Mastered"),
        ("#378ADD", "In Progress"),
        ("#D3D1C7", "Not Started"),
    ]
    legend_html = " ".join(
        f"<span style='display:inline-flex;align-items:center;gap:4px;margin-right:10px;"
        f"font-size:0.75rem;'>"
        f"<span style='width:10px;height:10px;border-radius:50%;background:{c};display:inline-block;'></span>"
        f"{l}</span>"
        for c, l in legend_items
    )
    st.markdown(legend_html, unsafe_allow_html=True)

    st.divider()

    st.subheader("🗓️ AI Study Plan")
    st.caption("A personalised 2-week plan for your remaining topics.")

    if "_study_plan" not in st.session_state:
        if st.button("✨ Generate Study Plan", type="primary", use_container_width=True):
            with st.spinner("llama3.2 is crafting your study plan..."):
                plan = generate_study_plan(course, level, path)
            st.session_state["_study_plan"] = plan
            st.rerun()
    else:
        st.markdown(
            f"<div class='plan-box'>{st.session_state['_study_plan']}</div>",
            unsafe_allow_html=True,
        )
        col_copy, col_regen = st.columns(2)
        with col_regen:
            if st.button("🔄 Regenerate", use_container_width=True):
                del st.session_state["_study_plan"]
                st.rerun()
        with col_copy:
            st.download_button(
                "⬇️ Download Plan",
                data=st.session_state["_study_plan"],
                file_name=f"guruai_study_plan_{course.replace(' ','_').lower()}.txt",
                mime="text/plain",
                use_container_width=True,
            )

with st.sidebar:
    st.markdown("### 🗺️ Path Summary")
    st.markdown(f"**Course:** {course}")
    st.markdown(f"**Level:** {level}")
    st.progress(stats["pct_done"] / 100)
    st.caption(
        f"{stats['mastered']} mastered · "
        f"{stats['in_prog']} in progress · "
        f"{stats['remaining']} remaining"
    )
    st.divider()
    current_topic = st.session_state.get(SK_TOPIC)
    if current_topic:
        st.markdown(f"**Active topic:**")
        st.info(current_topic, icon="📖")
        st.caption("Go to Step 5 to study it.")
    else:
        next_idx = get_next_topic_index(path)
        if path:
            st.caption(f"**Up next:** {path[next_idx]['topic']}")
            st.caption("Click Study on any topic above.")