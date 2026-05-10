"""
GuruAI - Step 7: Doubt Resolver
A dedicated full-page doubt resolution experience:
  • Ask any question about any topic in your course
  • Choose explanation style (beginner / student / expert / ELI5)
  • Persistent doubt history within the session
  • Bookmark important answers
  • Follow-up questions on the same doubt
  • Export all doubts & answers
"""

import datetime
import json
import streamlit as st

from config import (
    APP_ICON,
    SK_COURSE, SK_SYLLABUS, SK_LEVEL, SK_TOPIC,
    SK_LEARNING_PATH,
)
from core.llm_client import chat_stream, is_ollama_running
from ui_helpers import load_global_css

st.set_page_config(
    page_title="Doubt Resolver · GuruAI",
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


# Each doubt entry: {id, topic, question, answer, style, timestamp, bookmarked, followups}
if "_doubt_history" not in st.session_state:
    st.session_state["_doubt_history"] = []
if "_active_doubt_id" not in st.session_state:
    st.session_state["_active_doubt_id"] = None
if "_followup_thread" not in st.session_state:
    st.session_state["_followup_thread"] = []     # [{role, content}]


def all_topics() -> list[str]:
    """Flat list of all topic names from the learning path."""
    path = st.session_state.get(SK_LEARNING_PATH, [])
    return [t["topic"] for t in path] if path else []


def build_doubt_system(topic: str, course: str, level: str, style: str) -> str:
    style_instructions = {
        "Like a complete beginner":
            "Use very simple words, no jargon. One idea at a time. Use analogies from everyday life.",
        "Like a student (standard)":
            "Use clear, textbook-friendly language. Include definitions and examples.",
        "Like a professional / expert":
            "Be precise and technical. Include edge cases, nuance, and depth.",
        "Like I'm 5 years old (ELI5)":
            "Use the simplest possible words and a fun story or toy analogy to explain.",
        "With a code example":
            "Always include a working, commented code snippet as part of the explanation.",
    }
    instruction = style_instructions.get(style, style_instructions["Like a student (standard)"])

    return f"""You are GuruAI, a patient and expert tutor for the course "{course}".
The student's level is: {level}.
The question is about: "{topic}".

Explanation style requested: {style}
Instruction: {instruction}

Rules:
- Answer ONLY the specific question asked. Do not pad with unrelated content.
- Be concise but complete. Aim for clarity over length.
- If the question involves code, always show a working example.
- End with one follow-up question to check the student's understanding."""


def add_doubt(topic: str, question: str, answer: str, style: str) -> int:
    """Add a new doubt to history. Returns its id."""
    doubt_id = len(st.session_state["_doubt_history"]) + 1
    st.session_state["_doubt_history"].append({
        "id":         doubt_id,
        "topic":      topic,
        "question":   question,
        "answer":     answer,
        "style":      style,
        "timestamp":  datetime.datetime.now().strftime("%d %b %Y, %I:%M %p"),
        "bookmarked": False,
        "followups":  [],          # [{role, content}]
    })
    return doubt_id


def toggle_bookmark(doubt_id: int) -> None:
    for d in st.session_state["_doubt_history"]:
        if d["id"] == doubt_id:
            d["bookmarked"] = not d["bookmarked"]
            break


def get_doubt(doubt_id: int) -> dict | None:
    for d in st.session_state["_doubt_history"]:
        if d["id"] == doubt_id:
            return d
    return None


def export_doubts() -> str:
    history = st.session_state.get("_doubt_history", [])
    lines   = [f"GuruAI — Doubt Resolution History", f"Course: {course}", "=" * 50, ""]
    for d in history:
        bm = " ⭐ BOOKMARKED" if d["bookmarked"] else ""
        lines += [
            f"[{d['timestamp']}]{bm}",
            f"Topic  : {d['topic']}",
            f"Style  : {d['style']}",
            f"Q: {d['question']}",
            f"A: {d['answer']}",
        ]
        if d.get("followups"):
            lines.append("Follow-ups:")
            for msg in d["followups"]:
                prefix = "  You : " if msg["role"] == "user" else "  AI  : "
                lines.append(prefix + msg["content"])
        lines += ["", "-" * 40, ""]
    return "\n".join(lines)


st.markdown('<span class="step-badge">DOUBT RESOLVER</span>', unsafe_allow_html=True)
st.title("🙋 Doubt Resolver")
st.caption(
    f"Ask any question about **{course}** and get a focused, "
    "personalised answer from GuruAI."
)
st.divider()

col_ask, col_hist = st.columns([3, 2], gap="large")


with col_ask:

    active_id = st.session_state.get("_active_doubt_id")
    active_doubt = get_doubt(active_id) if active_id else None

    if active_doubt:
        st.markdown(f"### 💬 Follow-up Thread")
        st.caption(
            f"Topic: **{active_doubt['topic']}**  ·  "
            f"Original question: *{active_doubt['question'][:60]}…*"
        )

        # Show original Q&A
        st.markdown(
            f"<div class='chat-role'>ORIGINAL QUESTION</div>"
            f"<div class='chat-bubble-user'>{active_doubt['question']}</div>"
            f"<div class='chat-role'>GURU AI</div>"
            f"<div class='chat-bubble-ai'>{active_doubt['answer']}</div>",
            unsafe_allow_html=True,
        )

        # Show follow-up thread
        for msg in active_doubt.get("followups", []):
            if msg["role"] == "user":
                st.markdown(
                    f"<div class='chat-role'>YOU</div>"
                    f"<div class='chat-bubble-user'>{msg['content']}</div>",
                    unsafe_allow_html=True,
                )
            else:
                st.markdown(
                    f"<div class='chat-role'>GURU AI</div>"
                    f"<div class='chat-bubble-ai'>{msg['content']}</div>",
                    unsafe_allow_html=True,
                )

        # Follow-up input
        followup = st.chat_input(
            "Ask a follow-up question…",
            key="followup_input",
        )

        col_back, col_bm = st.columns(2)
        with col_back:
            if st.button("← Back to new doubt", use_container_width=True):
                st.session_state["_active_doubt_id"] = None
                st.rerun()
        with col_bm:
            bm_label = "⭐ Bookmarked" if active_doubt["bookmarked"] else "☆ Bookmark"
            if st.button(bm_label, use_container_width=True, key="bm_active"):
                toggle_bookmark(active_id)
                st.rerun()

        if followup:
            # Build message thread: original Q&A + all follow-ups + new message
            level   = st.session_state.get(SK_LEVEL, "Beginner")
            system  = build_doubt_system(
                active_doubt["topic"], course, level, active_doubt["style"]
            )
            thread  = [
                {"role": "user",      "content": active_doubt["question"]},
                {"role": "assistant", "content": active_doubt["answer"]},
            ] + active_doubt.get("followups", []) + [
                {"role": "user",      "content": followup}
            ]

            with st.spinner("GuruAI is thinking…"):
                fu_answer = ""
                for token in chat_stream(thread, system_prompt=system):
                    fu_answer += token

            # Save into doubt record
            for d in st.session_state["_doubt_history"]:
                if d["id"] == active_id:
                    d["followups"].append({"role": "user",      "content": followup})
                    d["followups"].append({"role": "assistant", "content": fu_answer})
                    break

            st.rerun()

    else:
        st.markdown("### Ask Your Doubt")

        topics      = all_topics()
        level       = st.session_state.get(SK_LEVEL, "Beginner")
        active_topic = st.session_state.get(SK_TOPIC)

        # Topic selector
        if topics:
            default_idx = topics.index(active_topic) if active_topic in topics else 0
            selected_topic = st.selectbox(
                "Topic",
                topics,
                index=default_idx,
                help="Select which topic your doubt is about.",
            )
        else:
            selected_topic = st.text_input(
                "Topic",
                value=active_topic or course,
                placeholder="e.g. Recursion, Newton's Laws, …",
            )

        # Explanation style
        style = st.selectbox(
            "Explain as…",
            [
                "Like a student (standard)",
                "Like a complete beginner",
                "Like a professional / expert",
                "Like I'm 5 years old (ELI5)",
                "With a code example",
            ],
            index=0,
            help="Choose how GuruAI should explain the answer.",
        )

        # Doubt text area
        doubt_text = st.text_area(
            "Your doubt or question",
            placeholder=(
                f"e.g. 'I don't understand why {selected_topic} works this way. "
                "Can you explain with a simple example?'"
            ),
            height=130,
            key="doubt_input_main",
        )

        # Quick doubt starters
        st.caption("**Quick starters — click to fill:**")
        qs_cols = st.columns(2)
        starters = [
            f"What is {selected_topic} and why is it important?",
            f"Can you explain {selected_topic} with a real-world example?",
            f"What's the difference between {selected_topic} and related concepts?",
            f"When should I use {selected_topic} and when should I avoid it?",
        ]
        for col, starter in zip(qs_cols * 2, starters):
            with col:
                if st.button(
                    starter[:55] + "…" if len(starter) > 55 else starter,
                    key=f"starter_{starter[:20]}",
                    use_container_width=True,
                ):
                    st.session_state["_prefill_doubt"] = starter
                    st.rerun()

        # Apply prefilled value
        if "_prefill_doubt" in st.session_state:
            doubt_text = st.session_state.pop("_prefill_doubt")

        st.markdown("")
        ask_btn = st.button(
            "💡 Resolve My Doubt",
            type="primary",
            use_container_width=True,
            disabled=not doubt_text.strip(),
        )

        if ask_btn and doubt_text.strip():
            system   = build_doubt_system(selected_topic, course, level, style)
            messages = [{"role": "user", "content": doubt_text}]

            with st.spinner("GuruAI is resolving your doubt…"):
                answer = ""
                for token in chat_stream(messages, system_prompt=system):
                    answer += token

            # Save to history
            new_id = add_doubt(selected_topic, doubt_text, answer, style)

            # Show answer inline
            st.divider()
            st.markdown("#### 💡 GuruAI's Answer")
            bm_col, _ = st.columns([1, 3])
            with bm_col:
                if st.button("☆ Bookmark this answer", key="bm_new"):
                    toggle_bookmark(new_id)
                    st.rerun()

            st.markdown(
                f"<div class='chat-bubble-ai'>{answer}</div>",
                unsafe_allow_html=True,
            )

            st.divider()
            col_fu, col_new = st.columns(2)
            with col_fu:
                if st.button(
                    "💬 Ask a follow-up",
                    use_container_width=True,
                    type="primary",
                ):
                    st.session_state["_active_doubt_id"] = new_id
                    st.rerun()
            with col_new:
                if st.button("🔄 Ask another doubt", use_container_width=True):
                    st.rerun()


with col_hist:
    history = st.session_state.get("_doubt_history", [])

    st.markdown("### 📚 Doubt History")

    # Filter + search
    col_hf1, col_hf2 = st.columns(2)
    with col_hf1:
        hist_filter = st.selectbox(
            "Show",
            ["All doubts", "Bookmarked ⭐", "With follow-ups"],
            key="hist_filter",
            label_visibility="collapsed",
        )
    with col_hf2:
        hist_search = st.text_input(
            "Search",
            placeholder="Search doubts…",
            key="hist_search",
            label_visibility="collapsed",
        )

    # Apply filter
    filtered_history = list(reversed(history))   # newest first
    if hist_filter == "Bookmarked ⭐":
        filtered_history = [d for d in filtered_history if d["bookmarked"]]
    elif hist_filter == "With follow-ups":
        filtered_history = [d for d in filtered_history if d.get("followups")]
    if hist_search.strip():
        q = hist_search.lower()
        filtered_history = [
            d for d in filtered_history
            if q in d["question"].lower() or q in d["topic"].lower() or q in d["answer"].lower()
        ]

    st.caption(f"{len(filtered_history)} of {len(history)} doubts shown")

    if not filtered_history:
        st.markdown(
            "<div class='empty-state'>"
            "🙋 No doubts yet.<br>Ask your first question on the left!"
            "</div>",
            unsafe_allow_html=True,
        )
    else:
        for d in filtered_history:
            bm_cls  = "doubt-card bookmarked" if d["bookmarked"] else "doubt-card"
            bm_icon = "⭐" if d["bookmarked"] else "☆"
            fu_count = len(d.get("followups", [])) // 2   # pairs of user+ai

            st.markdown(
                f"<div class='{bm_cls}'>"
                f"<div class='doubt-q'>Q{d['id']}: {d['question']}</div>"
                f"<div class='doubt-a'>{d['answer'][:220]}{'…' if len(d['answer']) > 220 else ''}</div>"
                f"<div class='doubt-meta'>"
                f"📌 {d['topic']}  ·  {d['style']}  ·  {d['timestamp']}"
                + (f"  ·  💬 {fu_count} follow-up{'s' if fu_count != 1 else ''}" if fu_count else "")
                + f"</div></div>",
                unsafe_allow_html=True,
            )

            col_bm, col_fu, col_del = st.columns(3)
            with col_bm:
                if st.button(
                    bm_icon,
                    key=f"bm_{d['id']}",
                    use_container_width=True,
                    help="Bookmark" if not d["bookmarked"] else "Remove bookmark",
                ):
                    toggle_bookmark(d["id"])
                    st.rerun()
            with col_fu:
                if st.button(
                    "💬 Follow-up",
                    key=f"fu_{d['id']}",
                    use_container_width=True,
                ):
                    st.session_state["_active_doubt_id"] = d["id"]
                    st.rerun()
            with col_del:
                if st.button(
                    "🗑️",
                    key=f"del_{d['id']}",
                    use_container_width=True,
                    help="Delete this doubt",
                ):
                    st.session_state["_doubt_history"] = [
                        x for x in history if x["id"] != d["id"]
                    ]
                    if st.session_state.get("_active_doubt_id") == d["id"]:
                        st.session_state["_active_doubt_id"] = None
                    st.rerun()

    if history:
        st.divider()
        col_exp, col_clr = st.columns(2)
        with col_exp:
            st.download_button(
                "📥 Export All",
                data      = export_doubts(),
                file_name = f"GuruAI_Doubts_{course.replace(' ','_')}.txt",
                mime      = "text/plain",
                use_container_width=True,
            )
        with col_clr:
            if st.button(
                "🗑️ Clear All",
                use_container_width=True,
                type="secondary",
            ):
                st.session_state["_doubt_history"]    = []
                st.session_state["_active_doubt_id"]  = None
                st.rerun()


with st.sidebar:
    history = st.session_state.get("_doubt_history", [])
    bookmarked = [d for d in history if d["bookmarked"]]

    st.markdown("### 🙋 Doubt Stats")
    st.metric("Total Doubts",     len(history))
    st.metric("Bookmarked ⭐",    len(bookmarked))
    st.metric("With Follow-ups",  sum(1 for d in history if d.get("followups")))

    if bookmarked:
        st.divider()
        st.markdown("**⭐ Bookmarked**")
        for d in bookmarked[-5:]:
            st.caption(f"Q{d['id']}: {d['question'][:45]}…")
            if st.button("Open →", key=f"sb_bm_{d['id']}", use_container_width=True):
                st.session_state["_active_doubt_id"] = d["id"]
                st.rerun()

    if history:
        st.divider()
        topics_asked = list({d["topic"] for d in history})
        st.markdown("**Topics asked about:**")
        for t in topics_asked[:6]:
            count = sum(1 for d in history if d["topic"] == t)
            st.caption(f"· {t} ({count})")