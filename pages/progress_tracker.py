"""
GuruAI - Step 6 (Final): Progress Tracker
Full learning analytics dashboard:
  • Overall course mastery overview
  • Per-unit and per-topic mastery breakdown
  • Study streak & session stats
  • Adaptive AI feedback & next-step recommendations
  • Parent / teacher report view
  • Export progress as JSON
"""

import json
import datetime
import streamlit as st
import plotly.graph_objects as go
import plotly.express as px
import pandas as pd

from config import (
    APP_ICON,
    SK_COURSE, SK_SYLLABUS, SK_LEVEL, SK_DIFFICULTY,
    SK_LEARNING_PATH, SK_PROGRESS, SK_TOPIC,
    MASTERY_THRESHOLD, PASS_THRESHOLD, FAIL_THRESHOLD,
    DIFFICULTY_LEVELS,
)
from core.llm_client import generate, is_ollama_running
from ui_helpers import load_global_css

st.set_page_config(
    page_title="Progress Tracker · GuruAI",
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

path = st.session_state.get(SK_LEARNING_PATH)
if not path:
    st.warning(
        "No learning path found. Complete **Steps 2 & 3** to load a syllabus and take the assessment.",
        icon="⚠️",
    )
    st.stop()


def level_color(level: str) -> str:
    return {
        "Beginner":     "#888780",
        "Elementary":   "#378ADD",
        "Intermediate": "#1D9E75",
        "Advanced":     "#BA7517",
        "Expert":       "#D85A30",
    }.get(level, "#888780")


def mastery_color(pct: int) -> str:
    if pct >= MASTERY_THRESHOLD:
        return "#1D9E75"
    elif pct >= 40:
        return "#BA7517"
    else:
        return "#888780"


def status_icon(t: dict) -> str:
    m = t.get("mastery", 0)
    if m >= MASTERY_THRESHOLD:
        return "✅"
    elif m > 0:
        return "📖"
    return "⭕"


level          = st.session_state.get(SK_LEVEL, "Beginner")
difficulty     = st.session_state.get(SK_DIFFICULTY, "Beginner")
total_topics   = len(path)
mastered_count = sum(1 for t in path if t.get("mastery", 0) >= MASTERY_THRESHOLD)
in_progress    = sum(1 for t in path if 0 < t.get("mastery", 0) < MASTERY_THRESHOLD)
not_started    = total_topics - mastered_count - in_progress
overall_pct    = int((mastered_count / total_topics) * 100) if total_topics else 0
avg_mastery    = int(sum(t.get("mastery", 0) for t in path) / total_topics) if total_topics else 0

# Unit-level aggregation
units_map: dict[str, list[dict]] = {}
for t in path:
    units_map.setdefault(t["unit"], []).append(t)

unit_stats = {}
for unit, topics in units_map.items():
    um = int(sum(t.get("mastery", 0) for t in topics) / len(topics))
    unit_stats[unit] = {
        "avg_mastery": um,
        "mastered":    sum(1 for t in topics if t.get("mastery", 0) >= MASTERY_THRESHOLD),
        "total":       len(topics),
        "topics":      topics,
    }

# Progress history
progress_data = st.session_state.get(SK_PROGRESS, {})
attempted_topics = [k for k, v in progress_data.items() if v.get("attempts")]
total_attempts   = sum(len(v.get("attempts", [])) for v in progress_data.values())


st.markdown('<span class="step-badge">PROGRESS TRACKER</span>', unsafe_allow_html=True)
st.title("Your Progress Dashboard")
st.caption(
    f"Course: **{course}**  ·  Level: **{level}**  ·  "
    f"Current Difficulty: **{difficulty}**  ·  "
    f"Last updated: {datetime.datetime.now().strftime('%d %b %Y, %I:%M %p')}"
)
st.divider()


c1, c2, c3, c4, c5, c6 = st.columns(6)
hero_stats = [
    (c1, f"{overall_pct}%",      "Course Complete",   level_color(level)),
    (c2, str(mastered_count),    "Topics Mastered ✅", "#1D9E75"),
    (c3, str(in_progress),       "In Progress 📖",    "#BA7517"),
    (c4, str(not_started),       "Not Started ⭕",    "#888780"),
    (c5, f"{avg_mastery}%",      "Avg Mastery",       mastery_color(avg_mastery)),
    (c6, str(total_attempts),    "Total Quiz Attempts","#7F77DD"),
]
for col, num, label, color in hero_stats:
    with col:
        st.markdown(
            f"<div class='stat-card'>"
            f"<div class='stat-num' style='color:{color}'>{num}</div>"
            f"<div class='stat-label'>{label}</div>"
            f"</div>",
            unsafe_allow_html=True,
        )

st.markdown("<br>", unsafe_allow_html=True)

# Overall progress bar
lc = level_color(level)
col_pbar, col_lbadge = st.columns([4, 1])
with col_pbar:
    st.markdown(f"**Overall course mastery — {overall_pct}%**")
    st.progress(overall_pct / 100)
with col_lbadge:
    lb = lc + "22"
    st.markdown(
        f"<div style='margin-top:0.3rem;'>"
        f"<span class='level-badge' style='background:{lb}; color:{lc};'>{level}</span>"
        f"</div>",
        unsafe_allow_html=True,
    )

st.divider()


tab_overview, tab_topics, tab_charts, tab_feedback, tab_report, tab_export = st.tabs([
    "🗂️  Overview",
    "📋  Topic Detail",
    "📊  Charts",
    "🤖  AI Feedback",
    "👨‍👩‍👧  Teacher Report",
    "📤  Export",
])


with tab_overview:

    # Next recommended topic
    next_topic = next(
        (t for t in path if t.get("mastery", 0) < MASTERY_THRESHOLD),
        None,
    )
    if next_topic:
        col_rec, col_btn = st.columns([3, 1])
        with col_rec:
            nm = next_topic.get("mastery", 0)
            nc = mastery_color(nm)
            st.info(
                f"**Next up:** {next_topic['topic']}  ·  Unit: {next_topic['unit']}  "
                f"·  Mastery: {nm}%",
                icon="👉",
            )
        with col_btn:
            st.markdown("<br>", unsafe_allow_html=True)
            if st.button("Go to Learning →", type="primary", use_container_width=True):
                st.session_state[SK_TOPIC] = next_topic["topic"]
                st.success(
                    f"Topic set to **{next_topic['topic']}**. "
                    "Head to **Step 5 · Interactive Learning** in the sidebar.",
                    icon="🚀",
                )
    else:
        st.success(
            "🏆 **Course Complete!** You've mastered every topic in this course.",
            icon="🎓",
        )

    st.markdown("<br>", unsafe_allow_html=True)

    # Unit mastery summary table
    st.markdown("### Unit Summary")
    for unit, stats in unit_stats.items():
        um       = stats["avg_mastery"]
        mc_unit  = mastery_color(um)
        u_pct    = int((stats["mastered"] / stats["total"]) * 100)

        col_u, col_bar, col_pct = st.columns([3, 4, 1])
        with col_u:
            st.markdown(f"**{unit}**")
            st.caption(f"{stats['mastered']}/{stats['total']} topics mastered")
        with col_bar:
            st.markdown(
                f"<div class='mastery-bar-wrap' style='margin-top:0.6rem'>"
                f"<div class='mastery-bar-fill' style='width:{um}%; background:{mc_unit};'></div>"
                f"</div>",
                unsafe_allow_html=True,
            )
        with col_pct:
            st.markdown(
                f"<div style='color:{mc_unit}; font-weight:600; font-size:0.88rem; "
                f"margin-top:0.5rem'>{um}%</div>",
                unsafe_allow_html=True,
            )


with tab_topics:

    # Filter controls
    col_f1, col_f2, col_f3 = st.columns(3)
    with col_f1:
        filter_unit = st.selectbox(
            "Filter by unit",
            ["All units"] + list(units_map.keys()),
            key="filter_unit",
        )
    with col_f2:
        filter_status = st.selectbox(
            "Filter by status",
            ["All", "Mastered ✅", "In Progress 📖", "Not Started ⭕"],
            key="filter_status",
        )
    with col_f3:
        sort_by = st.selectbox(
            "Sort by",
            ["Learning path order", "Mastery (high → low)", "Mastery (low → high)"],
            key="sort_by",
        )

    # Apply filters
    filtered = list(path)
    if filter_unit != "All units":
        filtered = [t for t in filtered if t["unit"] == filter_unit]
    if filter_status == "Mastered ✅":
        filtered = [t for t in filtered if t.get("mastery", 0) >= MASTERY_THRESHOLD]
    elif filter_status == "In Progress 📖":
        filtered = [t for t in filtered if 0 < t.get("mastery", 0) < MASTERY_THRESHOLD]
    elif filter_status == "Not Started ⭕":
        filtered = [t for t in filtered if t.get("mastery", 0) == 0]

    if sort_by == "Mastery (high → low)":
        filtered = sorted(filtered, key=lambda x: x.get("mastery", 0), reverse=True)
    elif sort_by == "Mastery (low → high)":
        filtered = sorted(filtered, key=lambda x: x.get("mastery", 0))

    st.caption(f"Showing {len(filtered)} of {total_topics} topics")
    st.markdown("")

    current_unit = None
    for t in filtered:
        # Unit separator
        if t["unit"] != current_unit:
            current_unit = t["unit"]
            st.markdown(
                f"<div class='unit-label'>{current_unit}</div>",
                unsafe_allow_html=True,
            )

        m  = t.get("mastery", 0)
        mc = mastery_color(m)
        si = status_icon(t)
        row_cls = (
            "topic-row mastered" if m >= MASTERY_THRESHOLD else
            "topic-row inprog"   if m > 0 else
            "topic-row"
        )

        # Attempt history from progress_data
        topic_prog = progress_data.get(t["topic"], {})
        attempts   = topic_prog.get("attempts", [])
        best       = max(attempts) if attempts else 0
        avg        = int(sum(attempts) / len(attempts)) if attempts else 0

        col_info, col_stats, col_jump = st.columns([4, 3, 1])

        with col_info:
            st.markdown(
                f"<div class='{row_cls}'>"
                f"<span style='font-size:1rem'>{si}</span>"
                f"<span style='flex:1; font-weight:500'>{t['topic']}</span>"
                f"<div class='mastery-bar-wrap' style='width:90px'>"
                f"<div class='mastery-bar-fill' style='width:{m}%; background:{mc};'></div>"
                f"</div>"
                f"<span style='font-size:0.75rem; color:{mc}; font-weight:600; width:35px'>{m}%</span>"
                f"</div>",
                unsafe_allow_html=True,
            )

        with col_stats:
            if attempts:
                st.caption(
                    f"🎯 {len(attempts)} attempt{'s' if len(attempts) > 1 else ''}  "
                    f"·  Best: {best}%  ·  Avg: {avg}%"
                )
            else:
                st.caption("Not attempted yet")

        with col_jump:
            if st.button("Study", key=f"jump_{t['topic']}", use_container_width=True):
                st.session_state[SK_TOPIC] = t["topic"]
                st.success(
                    f"Topic set to **{t['topic']}**. "
                    "Go to **Step 5 · Interactive Learning** in the sidebar.",
                    icon="🚀",
                )


with tab_charts:

    col_donut, col_radar = st.columns(2)

    with col_donut:
        st.markdown("**Completion Breakdown**")
        fig_donut = go.Figure(go.Pie(
            labels  = ["Mastered", "In Progress", "Not Started"],
            values  = [mastered_count, in_progress, not_started],
            hole    = 0.60,
            marker  = dict(colors=["#1D9E75", "#BA7517", "#D3D1C7"],
                           line=dict(color="rgba(0,0,0,0)", width=0)),
            textinfo= "label+percent",
            hovertemplate="%{label}: %{value} topics<extra></extra>",
        ))
        fig_donut.add_annotation(
            text      = f"<b>{overall_pct}%</b><br>done",
            x=0.5, y=0.5,
            font      = dict(size=15),
            showarrow = False,
        )
        fig_donut.update_layout(
            showlegend   = False,
            margin       = dict(t=10, b=10, l=10, r=10),
            height       = 280,
            paper_bgcolor= "rgba(0,0,0,0)",
            plot_bgcolor = "rgba(0,0,0,0)",
        )
        st.plotly_chart(fig_donut, use_container_width=True)

    with col_radar:
        st.markdown("**Unit Mastery Radar**")
        unit_names_r = list(unit_stats.keys())
        unit_vals    = [unit_stats[u]["avg_mastery"] for u in unit_names_r]

        # Abbreviate long unit names
        labels_r = [u[:18] + "…" if len(u) > 18 else u for u in unit_names_r]

        fig_radar = go.Figure(go.Scatterpolar(
            r     = unit_vals + [unit_vals[0]],
            theta = labels_r  + [labels_r[0]],
            fill  = "toself",
            fillcolor = "rgba(127,119,221,0.15)",
            line  = dict(color="#7F77DD", width=2),
            hovertemplate="%{theta}: %{r}%<extra></extra>",
        ))
        fig_radar.update_layout(
            polar = dict(
                radialaxis=dict(
                    visible  = True,
                    range    = [0, 100],
                    tickfont = dict(size=9),
                    gridcolor= "rgba(128,128,128,0.2)",
                ),
                angularaxis=dict(tickfont=dict(size=9)),
            ),
            showlegend   = False,
            margin       = dict(t=20, b=20, l=30, r=30),
            height       = 280,
            paper_bgcolor= "rgba(0,0,0,0)",
            plot_bgcolor = "rgba(0,0,0,0)",
        )
        st.plotly_chart(fig_radar, use_container_width=True)

    st.divider()

    st.markdown("**Average Mastery per Unit**")
    u_names_b = [u[:28] + "…" if len(u) > 28 else u for u in unit_stats.keys()]
    u_vals_b  = [unit_stats[u]["avg_mastery"] for u in unit_stats]
    u_colors  = [
        "#1D9E75" if v >= MASTERY_THRESHOLD else
        "#BA7517" if v >= 40 else
        "#D3D1C7"
        for v in u_vals_b
    ]
    fig_ubar = go.Figure(go.Bar(
        x               = u_vals_b,
        y               = u_names_b,
        orientation     = "h",
        marker          = dict(color=u_colors, cornerradius=4),
        text            = [f"{v}%" for v in u_vals_b],
        textposition    = "outside",
        hovertemplate   = "%{y}: %{x}%<extra></extra>",
    ))
    fig_ubar.update_layout(
        xaxis       = dict(range=[0, 118], visible=False),
        yaxis       = dict(autorange="reversed"),
        margin      = dict(t=10, b=10, l=10, r=50),
        height      = max(180, len(u_names_b) * 40),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor ="rgba(0,0,0,0)",
    )
    st.plotly_chart(fig_ubar, use_container_width=True)

    st.divider()

    st.markdown("**Topic-level Mastery Heatmap**")
    df_heat = pd.DataFrame([
        {
            "Topic":   t["topic"][:28],
            "Unit":    t["unit"],
            "Mastery": t.get("mastery", 0),
            "Status":  (
                "Mastered" if t.get("mastery", 0) >= MASTERY_THRESHOLD else
                "In Progress" if t.get("mastery", 0) > 0 else
                "Not Started"
            ),
        }
        for t in path
    ])
    fig_heat = px.bar(
        df_heat,
        x               = "Topic",
        y               = "Mastery",
        color           = "Mastery",
        color_continuous_scale = ["#D3D1C7", "#EF9F27", "#1D9E75"],
        range_color     = [0, 100],
        hover_data      = ["Unit", "Status"],
        labels          = {"Mastery": "Mastery %"},
    )
    fig_heat.add_hline(
        y                   = MASTERY_THRESHOLD,
        line_dash           = "dot",
        line_color          = "#1D9E75",
        annotation_text     = f"Mastery threshold ({MASTERY_THRESHOLD}%)",
        annotation_position = "top right",
    )
    fig_heat.update_layout(
        xaxis        = dict(tickangle=-40, tickfont=dict(size=9)),
        yaxis        = dict(range=[0, 115]),
        coloraxis_showscale = False,
        margin       = dict(t=10, b=110, l=10, r=10),
        height       = 320,
        paper_bgcolor= "rgba(0,0,0,0)",
        plot_bgcolor = "rgba(0,0,0,0)",
    )
    st.plotly_chart(fig_heat, use_container_width=True)

    if attempted_topics:
        st.divider()
        st.markdown("**Quiz Score History by Topic**")
        rows = []
        for topic_name, data in progress_data.items():
            for i, score in enumerate(data.get("attempts", []), 1):
                rows.append({"Topic": topic_name[:22], "Attempt": i, "Score": score})
        if rows:
            df_hist = pd.DataFrame(rows)
            fig_line = px.line(
                df_hist,
                x       = "Attempt",
                y       = "Score",
                color   = "Topic",
                markers = True,
                labels  = {"Score": "Quiz Score (%)", "Attempt": "Attempt #"},
            )
            fig_line.add_hline(
                y                   = MASTERY_THRESHOLD,
                line_dash           = "dot",
                line_color          = "#1D9E75",
                annotation_text     = f"Mastery ({MASTERY_THRESHOLD}%)",
                annotation_position = "top right",
            )
            fig_line.update_layout(
                margin       = dict(t=10, b=10, l=10, r=10),
                height       = 300,
                paper_bgcolor= "rgba(0,0,0,0)",
                plot_bgcolor = "rgba(0,0,0,0)",
                legend       = dict(font=dict(size=10)),
            )
            st.plotly_chart(fig_line, use_container_width=True)


with tab_feedback:
    st.markdown("### 🤖 Personalised AI Feedback")
    st.caption(
        "GuruAI analyses your progress and gives you targeted advice, "
        "motivation, and a suggested next-step study plan."
    )

    # Build a progress summary string for the prompt
    mastered_list    = [t["topic"] for t in path if t.get("mastery", 0) >= MASTERY_THRESHOLD]
    struggling_list  = [
        t["topic"] for t in path
        if 0 < t.get("mastery", 0) < PASS_THRESHOLD
    ]
    not_started_list = [t["topic"] for t in path if t.get("mastery", 0) == 0]

    col_fb_btn, _ = st.columns([1, 2])
    with col_fb_btn:
        gen_fb = st.button(
            "✨ Generate My Feedback Report",
            type="primary",
            use_container_width=True,
            key="gen_feedback",
        )

    if gen_fb or st.session_state.get("_feedback_text"):
        if gen_fb:
            prompt = f"""
You are GuruAI, a supportive and expert tutor.

Student's course: {course}
Student's level: {level}
Current difficulty: {difficulty}
Overall mastery: {overall_pct}%
Average mastery across all topics: {avg_mastery}%

Topics mastered ({len(mastered_list)}): {', '.join(mastered_list[:10]) or 'None yet'}
Topics needing work ({len(struggling_list)}): {', '.join(struggling_list[:8]) or 'None'}
Topics not yet started ({len(not_started_list)}): {', '.join(not_started_list[:8]) or 'None'}
Total quiz attempts: {total_attempts}

Write a warm, personalised feedback report for the student. Structure it as:

1. **Overall Assessment** (2–3 sentences praising their effort and summarising where they stand)
2. **Strengths** (specific topics/units they've done well in)
3. **Areas to Focus On** (specific topics to revisit, with a brief tip for each)
4. **Next Steps** (a clear 3-step action plan for this week)
5. **Motivational Close** (1–2 encouraging sentences)

Be specific, warm, and actionable. Use their actual topic names. Keep it concise (under 350 words).
"""
            with st.spinner("GuruAI is analysing your progress and writing feedback..."):
                feedback_text = generate(prompt)
            st.session_state["_feedback_text"] = feedback_text

        feedback_text = st.session_state.get("_feedback_text", "")
        if feedback_text:
            st.markdown(
                f"<div class='feedback-box'>{feedback_text}</div>",
                unsafe_allow_html=True,
            )
            st.divider()

            col_regen, col_copy = st.columns(2)
            with col_regen:
                if st.button("🔄 Regenerate Feedback", key="regen_feedback"):
                    st.session_state.pop("_feedback_text", None)
                    st.rerun()
            with col_copy:
                st.download_button(
                    "📋 Download Feedback",
                    data     = feedback_text,
                    file_name= f"GuruAI_feedback_{course.replace(' ','_')}.txt",
                    mime     = "text/plain",
                )

    if struggling_list:
        st.divider()
        st.markdown("### 🎯 Priority Drill List")
        st.caption("Topics where your score is below the pass threshold — focus here first.")
        for topic_name in struggling_list[:6]:
            m = next((t.get("mastery", 0) for t in path if t["topic"] == topic_name), 0)
            mc = mastery_color(m)
            col_t, col_m, col_b = st.columns([4, 2, 1])
            with col_t:
                st.markdown(f"**{topic_name}**")
            with col_m:
                st.markdown(
                    f"<div class='mastery-bar-wrap'>"
                    f"<div class='mastery-bar-fill' style='width:{m}%; background:{mc};'></div>"
                    f"</div><span style='font-size:0.75rem; color:{mc}'>{m}%</span>",
                    unsafe_allow_html=True,
                )
            with col_b:
                if st.button("Drill →", key=f"drill_{topic_name}", use_container_width=True):
                    st.session_state[SK_TOPIC] = topic_name
                    st.success(
                        f"Topic set to **{topic_name}**. "
                        "Head to **Step 5 · Interactive Learning**.",
                        icon="🚀",
                    )


with tab_report:
    st.markdown("### 👨‍👩‍👧 Teacher / Parent Dashboard")
    st.caption(
        "A clean summary of the student's learning progress, "
        "suitable for sharing with a teacher or parent."
    )

    today = datetime.datetime.now().strftime("%d %B %Y")

    # Student info inputs
    col_name, col_grade = st.columns(2)
    with col_name:
        student_name = st.text_input("Student name (optional)", placeholder="e.g. Arjun Sharma")
    with col_grade:
        student_grade = st.text_input("Grade / Class (optional)", placeholder="e.g. Class 10 / Grade 11")

    st.divider()

    # Report preview
    name_display  = student_name  or "Student"
    grade_display = f" · {student_grade}" if student_grade else ""

    st.markdown(
        f"<div class='report-section'>"
        f"<h4>📄 GuruAI Progress Report</h4>"
        f"<p><strong>Student:</strong> {name_display}{grade_display}</p>"
        f"<p><strong>Course:</strong> {course}</p>"
        f"<p><strong>Report Date:</strong> {today}</p>"
        f"<p><strong>Assessed Level:</strong> {level} &nbsp;|&nbsp; "
        f"<strong>Current Difficulty:</strong> {difficulty}</p>"
        f"</div>",
        unsafe_allow_html=True,
    )

    st.markdown(
        f"<div class='report-section'>"
        f"<h4>📊 Overall Progress</h4>"
        f"<p>Course completion: <strong>{overall_pct}%</strong></p>"
        f"<p>Average mastery across all topics: <strong>{avg_mastery}%</strong></p>"
        f"<p>Topics mastered: <strong>{mastered_count} / {total_topics}</strong></p>"
        f"<p>Total quiz attempts: <strong>{total_attempts}</strong></p>"
        f"</div>",
        unsafe_allow_html=True,
    )

    # Unit breakdown table
    st.markdown("**Unit-wise Performance**")
    report_rows = []
    for unit, stats in unit_stats.items():
        um = stats["avg_mastery"]
        report_rows.append({
            "Unit":             unit,
            "Topics Mastered":  f"{stats['mastered']}/{stats['total']}",
            "Avg Mastery":      f"{um}%",
            "Status":           "✅ Done" if um >= MASTERY_THRESHOLD else
                                "📖 In Progress" if um > 0 else "⭕ Not Started",
        })
    df_report = pd.DataFrame(report_rows)
    st.dataframe(df_report, use_container_width=True, hide_index=True)

    # Strengths & weaknesses
    col_str, col_weak = st.columns(2)
    with col_str:
        st.markdown("**💪 Strengths**")
        strong = [t["topic"] for t in path if t.get("mastery", 0) >= MASTERY_THRESHOLD]
        if strong:
            for s in strong[:8]:
                st.markdown(f"  ✅ {s}")
        else:
            st.caption("No topics mastered yet.")

    with col_weak:
        st.markdown("**🎯 Needs Attention**")
        weak = [t["topic"] for t in path if t.get("mastery", 0) < PASS_THRESHOLD and t.get("mastery", 0) > 0]
        if weak:
            for w in weak[:8]:
                m = next((t.get("mastery",0) for t in path if t["topic"]==w), 0)
                st.markdown(f"  ⚠️ {w} ({m}%)")
        else:
            st.caption("No struggling topics detected yet.")

    st.divider()

    # Download report as text
    report_text = f"""GuruAI Progress Report
======================
Student   : {name_display}{grade_display}
Course    : {course}
Date      : {today}
Level     : {level}
Difficulty: {difficulty}

OVERALL PROGRESS
-----------------
Course Completion : {overall_pct}%
Average Mastery   : {avg_mastery}%
Topics Mastered   : {mastered_count} / {total_topics}
Quiz Attempts     : {total_attempts}

UNIT PERFORMANCE
-----------------
""" + "\n".join(
        f"{u}: {unit_stats[u]['mastered']}/{unit_stats[u]['total']} mastered "
        f"(avg {unit_stats[u]['avg_mastery']}%)"
        for u in unit_stats
    ) + f"""

STRENGTHS
---------
{chr(10).join('- ' + t for t in strong[:10]) or 'None yet'}

NEEDS ATTENTION
---------------
{chr(10).join(f"- {t['topic']} ({t.get('mastery',0)}%)" for t in path if 0 < t.get('mastery',0) < PASS_THRESHOLD)[:400] or 'None'}

Generated by GuruAI · Powered by llama3.2 (Ollama)
"""
    st.download_button(
        "📥 Download Report (.txt)",
        data      = report_text,
        file_name = f"GuruAI_Report_{name_display.replace(' ','_')}_{course.replace(' ','_')}.txt",
        mime      = "text/plain",
        type      = "primary",
    )


with tab_export:
    st.markdown("### 📤 Export Your Progress Data")
    st.caption("Download your full progress data to back it up or share it.")

    export_data = {
        "exported_at":    datetime.datetime.now().isoformat(),
        "course":         course,
        "level":          level,
        "difficulty":     difficulty,
        "overall_pct":    overall_pct,
        "avg_mastery":    avg_mastery,
        "total_topics":   total_topics,
        "mastered_count": mastered_count,
        "in_progress":    in_progress,
        "not_started":    not_started,
        "total_attempts": total_attempts,
        "learning_path":  path,
        "progress_data":  progress_data,
        "unit_stats": {
            u: {
                "avg_mastery": s["avg_mastery"],
                "mastered":    s["mastered"],
                "total":       s["total"],
            }
            for u, s in unit_stats.items()
        },
    }

    st.json(export_data, expanded=False)

    col_dl1, col_dl2 = st.columns(2)
    with col_dl1:
        st.download_button(
            "📥 Download as JSON",
            data      = json.dumps(export_data, indent=2),
            file_name = f"GuruAI_{course.replace(' ','_')}_progress.json",
            mime      = "application/json",
            type      = "primary",
            use_container_width=True,
        )
    with col_dl2:
        # CSV export — flat topic list
        df_csv = pd.DataFrame([
            {
                "Unit":          t["unit"],
                "Topic":         t["topic"],
                "Mastery_%":     t.get("mastery", 0),
                "Status":        t.get("status", "not_started"),
                "Quiz_Attempts": len(progress_data.get(t["topic"], {}).get("attempts", [])),
                "Best_Score_%":  max(progress_data.get(t["topic"], {}).get("attempts", [0])),
                "Avg_Score_%":   int(
                    sum(progress_data.get(t["topic"], {}).get("attempts", [0])) /
                    max(len(progress_data.get(t["topic"], {}).get("attempts", [0])), 1)
                ),
            }
            for t in path
        ])
        st.download_button(
            "📊 Download as CSV",
            data      = df_csv.to_csv(index=False),
            file_name = f"GuruAI_{course.replace(' ','_')}_progress.csv",
            mime      = "text/csv",
            use_container_width=True,
        )

    st.divider()

    # Reset option
    st.markdown("### ⚠️ Reset Progress")
    st.warning(
        "This will **reset all mastery scores and quiz history** for this course. "
        "Your course and syllabus selection will be kept.",
        icon="⚠️",
    )
    confirm_reset = st.checkbox("I understand this cannot be undone")
    if confirm_reset:
        if st.button("🔴 Reset All Progress", type="primary"):
            # Reset mastery on all topics
            for t in path:
                t["mastery"] = 0
                t["status"]  = "not_started"
            st.session_state[SK_LEARNING_PATH] = path
            st.session_state[SK_PROGRESS]      = {}
            st.session_state[SK_LEVEL]         = "Beginner"
            st.session_state[SK_DIFFICULTY]    = "Beginner"
            from config import SK_CHAT_HISTORY
            st.session_state[SK_CHAT_HISTORY]  = []
            st.session_state.pop("_feedback_text", None)
            st.success("Progress reset. Retake the assessment to set your level again.", icon="✅")
            st.rerun()


with st.sidebar:
    st.markdown("### 📈 Quick Stats")
    lc = level_color(level)
    st.markdown(
        f"**Level:** <span style='color:{lc}; font-weight:600'>{level}</span>",
        unsafe_allow_html=True,
    )
    st.progress(overall_pct / 100, text=f"{overall_pct}% complete")
    st.metric("Mastered",    mastered_count, f"of {total_topics} topics")
    st.metric("Avg Mastery", f"{avg_mastery}%")
    st.metric("Quiz Attempts", total_attempts)

    if not_started > 0:
        st.divider()
        st.caption(f"⭕ {not_started} topics not started yet.")
    if mastered_count == total_topics:
        st.divider()
        st.success("🏆 Course Complete!", icon="🎓")