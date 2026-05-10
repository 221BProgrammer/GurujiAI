"""
GuruAI - utils/ui_components.py
Reusable Streamlit UI components used across all pages.
Provides:
  • Page header with step badge
  • Ollama status banner
  • Course & topic breadcrumb
  • Mastery progress bar (inline HTML)
  • Topic card (with mastery, status, jump button)
  • Unit summary row
  • Stat card grid
  • Level badge
  • Difficulty badge
  • Quiz question renderer (MCQ, T/F, FITB, Short Answer, Code)
  • Quiz result card
  • Activity feed item
  • Empty state placeholder
  • Confirmation dialog (with checkbox guard)
  • Sidebar progress summary
  • Navigation guard (warn if prerequisites not met)
  • Toast-style notification
  • Loading spinner wrapper
  • Colour helpers
"""

import streamlit as st
from typing import Callable

from config import (
    APP_ICON, APP_NAME,
    MASTERY_THRESHOLD, PASS_THRESHOLD,
    DIFFICULTY_LEVELS,
)


def level_color(level: str) -> str:
    """Return the hex colour for a difficulty level."""
    return {
        "Beginner":     "#888780",
        "Elementary":   "#378ADD",
        "Intermediate": "#1D9E75",
        "Advanced":     "#BA7517",
        "Expert":       "#D85A30",
    }.get(level, "#888780")


def mastery_color(pct: int) -> str:
    """Return a colour based on mastery percentage."""
    if pct >= MASTERY_THRESHOLD:
        return "#1D9E75"   # green  — mastered
    elif pct >= PASS_THRESHOLD:
        return "#BA7517"   # amber  — passing
    elif pct > 0:
        return "#E07B4F"   # orange — in progress
    return "#D3D1C7"       # gray   — not started


def difficulty_colors(difficulty: str) -> tuple[str, str]:
    """Return (background, foreground) colours for a difficulty badge."""
    return {
        "beginner":     ("rgba(29,158,117,0.12)",  "#1D9E75"),
        "elementary":   ("rgba(55,138,221,0.12)",  "#378ADD"),
        "intermediate": ("rgba(186,117,23,0.12)",  "#BA7517"),
        "advanced":     ("rgba(216,90,48,0.12)",   "#D85A30"),
        "expert":       ("rgba(136,135,128,0.12)", "#888780"),
    }.get(difficulty.lower(), ("rgba(128,128,128,0.12)", "#888780"))


def status_icon(mastery: int, status: str = "") -> str:
    """Return an emoji icon for a topic's mastery/status."""
    if status == "review":
        return "🔁"
    if mastery >= MASTERY_THRESHOLD:
        return "✅"
    elif mastery > 0:
        return "📖"
    return "⭕"



def inject_global_styles() -> None:
    """
    Inject shared CSS into the page.
    Call once per page at the top — idempotent (Streamlit deduplicates).
    """
    st.markdown("""
<style>
.step-badge {
    background: #7F77DD;
    color: white;
    font-size: 0.7rem;
    font-weight: 600;
    padding: 2px 10px;
    border-radius: 20px;
    letter-spacing: 0.05em;
    display: inline-block;
    margin-bottom: 0.4rem;
}
.level-badge, .diff-badge {
    display: inline-block;
    padding: 2px 10px;
    border-radius: 20px;
    font-size: 0.75rem;
    font-weight: 600;
}

.gu-card {
    border: 1.5px solid rgba(128,128,128,0.15);
    border-radius: 14px;
    padding: 1.1rem 1.3rem;
    margin-bottom: 0.8rem;
    transition: border-color 0.15s;
}
.gu-card:hover { border-color: rgba(127,119,221,0.35); }
.gu-card.mastered { border-color: rgba(29,158,117,0.35); background: rgba(29,158,117,0.04); }
.gu-card.active   { border-color: #7F77DD; background: rgba(127,119,221,0.06); }

.gu-bar-wrap {
    background: rgba(128,128,128,0.12);
    border-radius: 6px;
    height: 8px;
    width: 100%;
    overflow: hidden;
    margin: 4px 0 2px;
}
.gu-bar-fill {
    height: 8px;
    border-radius: 6px;
    transition: width 0.5s ease;
}

.gu-stat-card {
    border: 1px solid rgba(128,128,128,0.14);
    border-radius: 12px;
    padding: 1rem 1.1rem;
    text-align: center;
}
.gu-stat-num   { font-size: 1.8rem; font-weight: 700; line-height: 1.1; }
.gu-stat-label { font-size: 0.73rem; opacity: 0.48; margin-top: 2px; }

.gu-topic-row {
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 0.55rem 0.9rem;
    border: 1px solid rgba(128,128,128,0.14);
    border-radius: 9px;
    margin-bottom: 0.35rem;
    font-size: 0.88rem;
}
.gu-topic-row.mastered { border-color: rgba(29,158,117,0.30); }
.gu-topic-row.active   { border-color: #7F77DD; }

.gu-q-card {
    border: 1.5px solid rgba(128,128,128,0.15);
    border-radius: 12px;
    padding: 1.1rem 1.3rem;
    margin-bottom: 1rem;
}
.gu-q-meta {
    font-size: 0.7rem;
    font-weight: 600;
    letter-spacing: 0.08em;
    opacity: 0.42;
    margin-bottom: 0.4rem;
}

.gu-chat-user {
    background: rgba(127,119,221,0.10);
    border: 1px solid rgba(127,119,221,0.20);
    border-radius: 14px 14px 4px 14px;
    padding: 0.65rem 1rem;
    margin: 0.4rem 0 0.4rem 3rem;
    font-size: 0.9rem;
    line-height: 1.55;
}
.gu-chat-ai {
    background: rgba(128,128,128,0.07);
    border: 1px solid rgba(128,128,128,0.13);
    border-radius: 14px 14px 14px 4px;
    padding: 0.65rem 1rem;
    margin: 0.4rem 3rem 0.4rem 0;
    font-size: 0.9rem;
    line-height: 1.65;
}
.gu-chat-role {
    font-size: 0.67rem;
    font-weight: 700;
    letter-spacing: 0.07em;
    opacity: 0.38;
    margin-bottom: 2px;
}

.gu-feed-item {
    display: flex;
    align-items: flex-start;
    gap: 9px;
    padding: 0.5rem 0.7rem;
    border-left: 2px solid rgba(128,128,128,0.18);
    margin-bottom: 0.35rem;
    font-size: 0.87rem;
}
.gu-feed-item.good { border-left-color: #1D9E75; }
.gu-feed-item.warn { border-left-color: #BA7517; }
.gu-feed-item.info { border-left-color: #7F77DD; }

.gu-empty {
    text-align: center;
    padding: 2.5rem 1rem;
    opacity: 0.40;
    font-size: 0.9rem;
}

.gu-unit-label {
    font-size: 0.71rem;
    font-weight: 700;
    letter-spacing: 0.09em;
    text-transform: uppercase;
    opacity: 0.38;
    margin: 1.1rem 0 0.4rem;
}
</style>
""", unsafe_allow_html=True)



def page_header(
    title: str,
    step: str = "",
    caption: str = "",
    divider: bool = True,
) -> None:
    """
    Render a consistent page header with optional step badge and caption.

    Args:
        title   : Page title.
        step    : Step badge text e.g. "STEP 1 OF 5" or "PROGRESS TRACKER".
        caption : Subtitle / description line.
        divider : Whether to render a divider below the header.

    Example:
        page_header("Course Selection", step="STEP 1 OF 5",
                    caption="Choose your subject to begin.")
    """
    if step:
        st.markdown(
            f'<span class="step-badge">{step}</span>',
            unsafe_allow_html=True,
        )
    st.title(title)
    if caption:
        st.caption(caption)
    if divider:
        st.divider()



def ollama_status_banner(running: bool, model_available: bool) -> None:
    """
    Render an Ollama connection status banner.
    Shows success / warning / error with fix instructions.

    Args:
        running         : Whether Ollama server is reachable.
        model_available : Whether llama3.2 is pulled and ready.
    """
    if running and model_available:
        st.success("🟢 Ollama + llama3.2 ready", icon="✅")
    elif running and not model_available:
        st.warning(
            "⚠️ Ollama is running but **llama3.2** is not available.  \n"
            "Run in your terminal: `ollama pull llama3.2`",
            icon="⚠️",
        )
    else:
        st.error(
            "🔴 **Ollama is not running.**  \n"
            "Start it with: `ollama serve`  \n"
            "Then refresh this page.",
            icon="🔴",
        )


def ollama_guard(running: bool, model_available: bool) -> bool:
    """
    Show error banner and stop page execution if Ollama is not ready.

    Returns:
        True if everything is OK (caller can proceed).
        Never returns False — calls st.stop() instead.
    """
    if not running:
        ollama_status_banner(False, False)
        st.stop()
    if not model_available:
        ollama_status_banner(True, False)
        st.stop()
    return True



def breadcrumb(
    course: str | None,
    topic: str | None = None,
    level: str | None = None,
) -> None:
    """
    Render a breadcrumb trail showing Course → Topic with optional level badge.

    Example output:
        🎓 Python  ›  Functions  [Intermediate]
    """
    parts = []
    if course:
        parts.append(f"🎓 **{course}**")
    if topic:
        parts.append(f"📖 {topic}")

    trail = "  ›  ".join(parts) if parts else ""

    if level:
        lc = level_color(level)
        lb = lc + "22"
        level_html = (
            f" &nbsp;<span class='level-badge' "
            f"style='background:{lb}; color:{lc}'>{level}</span>"
        )
    else:
        level_html = ""

    if trail:
        st.markdown(
            f"<div style='font-size:0.88rem; opacity:0.65; margin-bottom:0.2rem'>"
            f"{trail}{level_html}</div>",
            unsafe_allow_html=True,
        )



def mastery_bar(
    pct: int,
    height: int = 8,
    show_label: bool = True,
    label_suffix: str = "",
) -> None:
    """
    Render an inline HTML mastery progress bar.

    Args:
        pct          : Mastery percentage (0–100).
        height       : Bar height in pixels.
        show_label   : Whether to show the percentage label below the bar.
        label_suffix : Extra text after the % e.g. " ✅ Mastered!"
    """
    mc = mastery_color(pct)
    st.markdown(
        f"<div class='gu-bar-wrap' style='height:{height}px'>"
        f"<div class='gu-bar-fill' style='width:{pct}%; background:{mc}; height:{height}px'>"
        f"</div></div>"
        + (
            f"<div style='font-size:0.74rem; color:{mc}; font-weight:600'>"
            f"{pct}%{label_suffix}</div>"
            if show_label else ""
        ),
        unsafe_allow_html=True,
    )


def mastery_bar_inline(pct: int, width: int = 80) -> str:
    """
    Return HTML string for a tiny inline mastery bar.
    Use inside larger HTML blocks.

    Args:
        width : Bar width in pixels.
    """
    mc = mastery_color(pct)
    return (
        f"<div style='display:inline-block; width:{width}px; height:7px; "
        f"background:rgba(128,128,128,0.12); border-radius:4px; overflow:hidden; vertical-align:middle'>"
        f"<div style='width:{pct}%; height:7px; background:{mc}; border-radius:4px;'></div></div>"
        f"<span style='font-size:0.72rem; color:{mc}; font-weight:600; margin-left:5px'>{pct}%</span>"
    )



def level_badge_html(level: str) -> str:
    """Return HTML string for a level badge."""
    lc = level_color(level)
    lb = lc + "22"
    return (
        f"<span class='level-badge' style='background:{lb}; color:{lc}'>"
        f"{level}</span>"
    )


def difficulty_badge_html(difficulty: str) -> str:
    """Return HTML string for a difficulty badge."""
    bg, fg = difficulty_colors(difficulty)
    return (
        f"<span class='diff-badge' style='background:{bg}; color:{fg}'>"
        f"{difficulty.capitalize()}</span>"
    )


def render_level_badge(level: str) -> None:
    """Render a level badge inline."""
    st.markdown(level_badge_html(level), unsafe_allow_html=True)



def stat_card(
    value: str,
    label: str,
    color: str = "#7F77DD",
    col=None,
) -> None:
    """
    Render a single stat card (number + label).

    Args:
        value : Display value e.g. "85%", "12".
        label : Card label e.g. "Topics Mastered".
        color : Hex colour for the value.
        col   : Streamlit column to render in (optional).
    """
    html = (
        f"<div class='gu-stat-card'>"
        f"<div class='gu-stat-num' style='color:{color}'>{value}</div>"
        f"<div class='gu-stat-label'>{label}</div>"
        f"</div>"
    )
    target = col if col else st
    target.markdown(html, unsafe_allow_html=True)


def stat_card_row(stats: list[tuple[str, str, str]]) -> None:
    """
    Render a row of stat cards.

    Args:
        stats : List of (value, label, color) tuples.

    Example:
        stat_card_row([
            ("85%", "Course Progress", "#1D9E75"),
            ("12",  "Mastered",        "#7F77DD"),
        ])
    """
    cols = st.columns(len(stats))
    for col, (value, label, color) in zip(cols, stats):
        with col:
            stat_card(value, label, color)



def topic_card(
    topic: dict,
    on_click_label: str = "Study",
    on_click_key: str = "",
    is_next: bool = False,
    show_attempts: bool = False,
    attempts: int = 0,
) -> bool:
    """
    Render a topic row card with mastery bar and action button.

    Args:
        topic          : Topic dict {"unit", "topic", "mastery", "status"}.
        on_click_label : Button label e.g. "Study", "Review", "Continue".
        on_click_key   : Unique key for the button.
        is_next        : Whether this is the "next up" topic (highlighted).
        show_attempts  : Whether to show the attempt count.
        attempts       : Number of quiz attempts for this topic.

    Returns:
        True if the button was clicked.
    """
    mastery    = topic.get("mastery", 0)
    topic_name = topic.get("topic", "")
    mc         = mastery_color(mastery)
    si         = status_icon(mastery, topic.get("status", ""))
    row_cls    = (
        "gu-topic-row mastered" if mastery >= MASTERY_THRESHOLD else
        "gu-topic-row active"   if is_next else
        "gu-topic-row"
    )
    next_tag = (
        " <small style='opacity:.4; font-size:0.68rem'>← next up</small>"
        if is_next else ""
    )
    attempt_tag = (
        f" <small style='opacity:.38; font-size:0.68rem'>· {attempts} attempt{'s' if attempts != 1 else ''}</small>"
        if show_attempts and attempts > 0 else ""
    )

    col_info, col_btn = st.columns([5, 1])

    with col_info:
        st.markdown(
            f"<div class='{row_cls}'>"
            f"<span style='font-size:1rem'>{si}</span>"
            f"<span style='flex:1; font-weight:500'>{topic_name}{next_tag}{attempt_tag}</span>"
            + mastery_bar_inline(mastery)
            + "</div>",
            unsafe_allow_html=True,
        )

    with col_btn:
        return st.button(
            on_click_label,
            key      = on_click_key or f"tc_{topic_name}",
            type     = "primary" if is_next else "secondary",
            use_container_width=True,
        )



def unit_header(
    unit_name: str,
    mastered: int,
    total: int,
) -> None:
    """
    Render a unit section header with mastery summary.

    Args:
        unit_name : Unit name.
        mastered  : Number of mastered topics in this unit.
        total     : Total topics in this unit.
    """
    col_name, col_count = st.columns([3, 1])
    with col_name:
        st.markdown(
            f"<div class='gu-unit-label'>{unit_name}</div>",
            unsafe_allow_html=True,
        )
    with col_count:
        pct = int((mastered / total) * 100) if total else 0
        mc  = mastery_color(pct)
        st.markdown(
            f"<div style='font-size:0.72rem; color:{mc}; text-align:right; "
            f"margin-top:1rem; font-weight:600'>{mastered}/{total}</div>",
            unsafe_allow_html=True,
        )



def render_question(
    q: dict,
    form_key_prefix: str = "q",
    disabled: bool = False,
) -> str | None:
    """
    Render a single quiz question and return the student's answer.
    Supports: MCQ, True/False, Fill in the Blank, Short Answer, Code.

    Args:
        q              : Question dict from question_generator.
        form_key_prefix: Prefix for widget keys (ensures uniqueness).
        disabled       : If True, render as read-only (for review mode).

    Returns:
        The student's answer string, or None if not answered yet.
    """
    qid        = str(q.get("id", ""))
    qtype      = q.get("type", "MCQ")
    difficulty = q.get("difficulty", "intermediate")
    topic      = q.get("topic", "")
    question   = q.get("question", "")
    code       = q.get("code", "")

    db, df = difficulty_colors(difficulty)
    diff_icon = {"beginner": "🟢", "intermediate": "🟡", "advanced": "🔴"}.get(
        difficulty.lower(), "⚪"
    )

    st.markdown(
        f"<div class='gu-q-card'>"
        f"<div class='gu-q-meta'>Q{qid} · "
        f"<span class='diff-badge' style='background:{db}; color:{df}'>{qtype}</span>"
        f" · {diff_icon} {difficulty.upper()} · {topic}"
        f"</div></div>",
        unsafe_allow_html=True,
    )

    st.markdown(question)

    if code and "```" not in question:
        lang = "python"   # default; could be inferred from course
        st.code(code, language=lang)

    answer = None
    widget_key = f"{form_key_prefix}_{qid}"

    if qtype in ("MCQ",) and q.get("options"):
        answer = st.radio(
            f"Select answer for Q{qid}",
            options  = q["options"],
            index    = None,
            key      = widget_key,
            disabled = disabled,
            label_visibility="collapsed",
        )

    elif qtype == "True/False":
        answer = st.radio(
            f"Select answer for Q{qid}",
            options  = ["True", "False"],
            index    = None,
            key      = widget_key,
            disabled = disabled,
            label_visibility="collapsed",
        )

    elif qtype == "Fill in the Blank":
        answer = st.text_input(
            "Fill in the blank:",
            key         = widget_key,
            disabled    = disabled,
            placeholder = "Type the missing word or phrase…",
        )

    elif qtype in ("Short Answer", "Long Answer"):
        answer = st.text_area(
            "Your answer:",
            key         = widget_key,
            disabled    = disabled,
            placeholder = "Write your answer here…",
            height      = 100 if qtype == "Short Answer" else 160,
        )

    elif qtype in ("Code Debug", "Code Completion"):
        answer = st.text_area(
            "Write / fix the code:",
            key         = widget_key,
            disabled    = disabled,
            placeholder = "Write your corrected / completed code here…",
            height      = 140,
        )

    st.markdown("---")
    return answer or None


def render_question_review(
    q: dict,
    user_answer: str,
    grade_result: dict | None = None,
) -> None:
    """
    Render a question in review mode (after submission).
    Shows the correct answer, the student's answer, and feedback.

    Args:
        q           : Original question dict.
        user_answer : What the student answered.
        grade_result: Grading result dict (optional — from auto_grade).
    """
    qtype       = q.get("type", "MCQ")
    is_correct  = (grade_result or {}).get("is_correct", user_answer == q.get("answer", ""))
    icon        = "✅" if is_correct else "❌"
    question    = q.get("question", "")

    with st.expander(f"{icon} Q{q.get('id','?')} — {question[:70]}…"):
        st.markdown(f"**Question:** {question}")

        if qtype == "MCQ" and q.get("options"):
            st.markdown("**Options:**")
            for opt in q["options"]:
                if opt == q.get("answer"):
                    st.markdown(f"  ✅ **{opt}** ← correct")
                elif opt == user_answer and not is_correct:
                    st.markdown(f"  ❌ ~~{opt}~~ ← your answer")
                else:
                    st.markdown(f"  · {opt}")
        else:
            st.markdown(f"**Your answer:** {user_answer or '—'}")
            st.markdown(f"**Correct answer:** {q.get('answer', '—')}")

        if grade_result:
            feedback = grade_result.get("feedback", "")
            if feedback:
                st.info(feedback, icon="💬")
            if grade_result.get("what_was_good"):
                st.caption(f"👍 {grade_result['what_was_good']}")
            if grade_result.get("what_to_improve"):
                st.caption(f"💡 {grade_result['what_to_improve']}")

        explanation = q.get("explanation", "")
        if explanation:
            st.markdown(f"**Explanation:** {explanation}")



def quiz_result_card(
    score_pct: int,
    correct: int,
    total: int,
    topic: str = "",
    new_mastery: int | None = None,
    new_difficulty: str | None = None,
) -> None:
    """
    Render a post-quiz result summary card with metrics and feedback.

    Args:
        score_pct      : Quiz score percentage.
        correct        : Number of correct answers.
        total          : Total questions.
        topic          : Topic name (for context).
        new_mastery    : Updated topic mastery % (optional).
        new_difficulty : Adjusted difficulty level (optional).
    """
    mc = mastery_color(score_pct)

    col1, col2, col3 = st.columns(3)

    with col1:
        st.metric("Quiz Score", f"{score_pct}%", f"{correct}/{total} correct")
        mastery_bar(score_pct, height=10)

    if new_mastery is not None:
        with col2:
            nm_color = mastery_color(new_mastery)
            st.metric("Topic Mastery", f"{new_mastery}%")
            mastery_bar(new_mastery, height=10)

    if new_difficulty:
        with col3:
            st.metric("Next Difficulty", new_difficulty)
            if score_pct >= 80:
                st.success("Excellent! Difficulty raised. 🚀")
            elif score_pct < 40:
                st.warning("Keep practising — difficulty eased. 💪")
            else:
                st.info("Good effort! Keep it up.")

    if new_mastery is not None and new_mastery >= MASTERY_THRESHOLD:
        st.success(
            f"🏆 **Topic Mastered!** You've mastered **{topic}**.",
            icon="🎓",
        )



def chat_bubble(role: str, content: str) -> None:
    """
    Render a single chat bubble.

    Args:
        role    : "user" or "assistant".
        content : Message text (markdown supported).
    """
    if role == "user":
        st.markdown(
            f"<div class='gu-chat-role'>YOU</div>"
            f"<div class='gu-chat-user'>{content}</div>",
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            f"<div class='gu-chat-role'>GURU AI</div>"
            f"<div class='gu-chat-ai'>{content}</div>",
            unsafe_allow_html=True,
        )


def render_chat_history(history: list[dict]) -> None:
    """
    Render a full chat history as bubbles.

    Args:
        history : List of {"role": str, "content": str} dicts.
    """
    for msg in history:
        chat_bubble(msg.get("role", "user"), msg.get("content", ""))



def activity_item(
    text: str,
    icon: str = "•",
    kind: str = "info",
) -> None:
    """
    Render a single activity feed item.

    Args:
        text : Activity description (markdown supported).
        icon : Emoji or symbol.
        kind : "good" | "warn" | "info" (controls left border colour).
    """
    st.markdown(
        f"<div class='gu-feed-item {kind}'>"
        f"<span style='font-size:1rem'>{icon}</span>"
        f"<span>{text}</span>"
        f"</div>",
        unsafe_allow_html=True,
    )


def render_activity_feed(items: list[dict]) -> None:
    """
    Render a list of activity items.

    Args:
        items : List of {"text": str, "icon": str, "kind": str} dicts.
    """
    if not items:
        empty_state("No activity yet this session.")
        return
    for item in items:
        activity_item(
            text = item.get("text", ""),
            icon = item.get("icon", "•"),
            kind = item.get("kind", "info"),
        )



def empty_state(
    message: str = "Nothing here yet.",
    emoji: str = "📭",
    hint: str = "",
) -> None:
    """
    Render a centred empty state placeholder.

    Args:
        message : Main message.
        emoji   : Large emoji shown above the message.
        hint    : Optional smaller hint text below.
    """
    st.markdown(
        f"<div class='gu-empty'>"
        f"<div style='font-size:2rem; margin-bottom:0.4rem'>{emoji}</div>"
        f"<div>{message}</div>"
        + (f"<div style='font-size:0.78rem; margin-top:0.3rem'>{hint}</div>" if hint else "")
        + "</div>",
        unsafe_allow_html=True,
    )



def confirm_action(
    warning_text: str,
    button_label: str = "Confirm",
    checkbox_label: str = "I understand this cannot be undone",
    key: str = "confirm",
) -> bool:
    """
    Render a confirmation guard (checkbox + button).
    The button is only enabled after the checkbox is checked.

    Args:
        warning_text   : Warning message to display.
        button_label   : Confirm button text.
        checkbox_label : Checkbox text.
        key            : Unique key prefix.

    Returns:
        True if the user checked the checkbox AND clicked the button.
    """
    st.warning(warning_text, icon="⚠️")
    checked = st.checkbox(checkbox_label, key=f"{key}_check")
    if checked:
        return st.button(button_label, type="primary", key=f"{key}_btn")
    return False



def navigation_guard(
    condition: bool,
    message: str,
    page_hint: str = "",
    stop: bool = True,
) -> bool:
    """
    Show a warning and optionally stop execution if a prerequisite is not met.

    Args:
        condition : If False, show warning and stop.
        message   : Warning message.
        page_hint : Suggestion for where to go e.g. "Step 1 · Course Selection".
        stop      : If True, call st.stop() when condition is False.

    Returns:
        True if condition is met, False otherwise (only if stop=False).

    Example:
        navigation_guard(
            bool(st.session_state.get(SK_COURSE)),
            "No course selected.",
            "Step 1 · Course Selection",
        )
    """
    if condition:
        return True
    full_msg = message
    if page_hint:
        full_msg += f" Go to **{page_hint}** in the sidebar."
    st.warning(full_msg, icon="⚠️")
    if stop:
        st.stop()
    return False



def sidebar_progress(
    course: str | None,
    level: str,
    overall_pct: int,
    mastered: int,
    total: int,
    current_topic: str | None = None,
    difficulty: str | None = None,
) -> None:
    """
    Render a compact progress summary in the sidebar.

    Args:
        course        : Course name.
        level         : Student's level.
        overall_pct   : Course completion %.
        mastered      : Number of mastered topics.
        total         : Total topics.
        current_topic : Active topic name (optional).
        difficulty    : Current difficulty (optional).
    """
    lc = level_color(level)

    st.markdown("### 📈 Progress")
    if course:
        st.markdown(f"**Course:** {course}")
    st.markdown(
        f"**Level:** <span style='color:{lc}; font-weight:600'>{level}</span>",
        unsafe_allow_html=True,
    )
    if difficulty:
        dc = level_color(difficulty)
        st.markdown(
            f"**Difficulty:** <span style='color:{dc}; font-weight:600'>{difficulty}</span>",
            unsafe_allow_html=True,
        )
    st.progress(overall_pct / 100, text=f"{overall_pct}% complete")
    st.caption(f"✅ {mastered} / {total} topics mastered")

    if current_topic:
        st.divider()
        st.markdown(f"**Active topic:**  \n{current_topic}")



def success_toast(message: str, icon: str = "✅") -> None:
    """Show a success notification using st.toast (Streamlit ≥ 1.28)."""
    try:
        st.toast(message, icon=icon)
    except AttributeError:
        st.success(message, icon=icon)


def info_banner(message: str, icon: str = "ℹ️") -> None:
    """Render a styled info banner."""
    st.info(message, icon=icon)


def next_step_banner(
    message: str,
    page_label: str,
    topic_name: str | None = None,
) -> None:
    """
    Render a 'what to do next' banner with an optional topic set action.

    Args:
        message    : Instruction text.
        page_label : Target page name e.g. "Step 5 · Interactive Learning".
        topic_name : If provided, sets SK_TOPIC in session state on button click.
    """
    from config import SK_TOPIC

    col_msg, col_btn = st.columns([3, 1])
    with col_msg:
        st.info(message, icon="👉")
    with col_btn:
        st.markdown("<br>", unsafe_allow_html=True)
        if st.button(f"Go to {page_label} →", type="primary", use_container_width=True):
            if topic_name:
                st.session_state[SK_TOPIC] = topic_name
            st.success(
                f"Head to **{page_label}** in the sidebar.",
                icon="🚀",
            )



def render_milestones(milestones: list[dict]) -> None:
    """
    Render milestone celebration banners.

    Args:
        milestones : List of {"emoji": str, "message": str} dicts
                     from path_generator.check_milestones().
    """
    for m in milestones:
        st.success(
            f"{m['emoji']} {m['message']}",
            icon=m.get("emoji", "🎉"),
        )



def hint_expander(hints: list[str], label: str = "💡 Show a hint") -> None:
    """
    Render a collapsible hints section for a question.

    Args:
        hints : List of hint strings.
        label : Expander label.
    """
    if not hints:
        return
    with st.expander(label):
        for i, hint in enumerate(hints, 1):
            st.markdown(f"**Hint {i}:** {hint}")



def topic_selector(
    path: list[dict],
    current_topic: str | None,
    key: str = "topic_sel",
    label: str = "Active topic",
) -> str | None:
    """
    Render a selectbox for switching the active topic.

    Args:
        path          : Full learning path.
        current_topic : Currently selected topic name.
        key           : Streamlit widget key.
        label         : Selectbox label.

    Returns:
        Selected topic name string, or None if path is empty.
    """
    if not path:
        st.caption("No topics available — load a syllabus first.")
        return None

    topic_names = [t["topic"] for t in path]
    default_idx = topic_names.index(current_topic) \
                  if current_topic in topic_names else 0

    return st.selectbox(
        label,
        options = topic_names,
        index   = default_idx,
        key     = key,
    )



def render_code(code: str, language: str = "python") -> None:
    """
    Render a code block with syntax highlighting.

    Args:
        code     : Code string.
        language : Programming language for syntax highlighting.
    """
    if code.strip():
        st.code(code, language=language)



def with_spinner(label: str, func: Callable, *args, **kwargs):
    """
    Run a function inside a spinner and return its result.

    Args:
        label : Spinner text.
        func  : Callable to run.
        *args, **kwargs : Arguments forwarded to func.

    Returns:
        Return value of func.

    Example:
        result = with_spinner("Generating quiz…", generate_quiz, topic, course)
    """
    with st.spinner(label):
        return func(*args, **kwargs)