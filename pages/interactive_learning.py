"""
GuruAI - Step 5: Interactive Learning
The core learning experience:
  • AI tutor chat (streaming, multi-turn) powered by llama3.2
  • Practice problem generator (MCQ / Short Answer / Fill-in-the-blank)
  • Auto-grading with explanation
  • Mastery score update after every quiz attempt
"""

import json
import streamlit as st

from config import (
    APP_ICON,
    SK_COURSE, SK_SYLLABUS, SK_LEVEL, SK_DIFFICULTY,
    SK_LEARNING_PATH, SK_PROGRESS, SK_TOPIC,
    SK_CHAT_HISTORY, SK_CURRENT_QUIZ, SK_QUIZ_ANSWERS,
    MASTERY_THRESHOLD, PASS_THRESHOLD, FAIL_THRESHOLD,
    DEFAULT_QUESTIONS_PER_QUIZ,
    DIFFICULTY_LEVELS,
)
from core.llm_client import chat_stream, generate_json, is_ollama_running
from ui_helpers import load_global_css

st.set_page_config(
    page_title="Interactive Learning · GuruAI",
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

path = st.session_state.get(SK_LEARNING_PATH)
if not path:
    st.warning("No learning path yet. Complete **Step 3 · Assessment** first.", icon="⚠️")
    st.stop()


if SK_CHAT_HISTORY not in st.session_state:
    st.session_state[SK_CHAT_HISTORY] = []
if SK_CURRENT_QUIZ not in st.session_state:
    st.session_state[SK_CURRENT_QUIZ] = None
if SK_QUIZ_ANSWERS not in st.session_state:
    st.session_state[SK_QUIZ_ANSWERS] = {}
if "_quiz_submitted" not in st.session_state:
    st.session_state["_quiz_submitted"] = False
if "_quiz_score" not in st.session_state:
    st.session_state["_quiz_score"] = None



def get_current_topic() -> dict | None:
    """Return the full topic dict from the learning path for the active topic."""
    active = st.session_state.get(SK_TOPIC)
    if not active:
        return None
    for t in st.session_state.get(SK_LEARNING_PATH, []):
        if t["topic"] == active:
            return t
    return None


def get_topic_mastery(topic_name: str) -> int:
    """Return mastery % for a given topic name."""
    for t in st.session_state.get(SK_LEARNING_PATH, []):
        if t["topic"] == topic_name:
            return t.get("mastery", 0)
    return 0


def update_mastery(topic_name: str, new_score: int) -> None:
    """
    Update mastery for a topic.
    Uses an exponential moving average so one bad attempt
    doesn't fully reset a previously earned score.
    """
    path = st.session_state.get(SK_LEARNING_PATH, [])
    for t in path:
        if t["topic"] == topic_name:
            old = t.get("mastery", 0)
            # Weighted blend: 60% new score, 40% existing
            blended = int(old * 0.4 + new_score * 0.6)
            t["mastery"] = blended
            if blended >= MASTERY_THRESHOLD:
                t["status"] = "mastered"
            elif blended > 0:
                t["status"] = "in_progress"
            break
    st.session_state[SK_LEARNING_PATH] = path

    # Also save per-topic history in SK_PROGRESS
    progress = st.session_state.get(SK_PROGRESS, {})
    if topic_name not in progress:
        progress[topic_name] = {"attempts": [], "mastery": 0}
    progress[topic_name]["attempts"].append(new_score)
    progress[topic_name]["mastery"] = get_topic_mastery(topic_name)
    st.session_state[SK_PROGRESS] = progress


def adapt_difficulty(score_pct: int) -> str:
    """Nudge difficulty up/down based on latest quiz score."""
    current = st.session_state.get(SK_DIFFICULTY, "Beginner")
    idx     = DIFFICULTY_LEVELS.index(current) if current in DIFFICULTY_LEVELS else 0

    if score_pct >= MASTERY_THRESHOLD and idx < len(DIFFICULTY_LEVELS) - 1:
        idx += 1   # move up
    elif score_pct < FAIL_THRESHOLD and idx > 0:
        idx -= 1   # move down

    new_level = DIFFICULTY_LEVELS[idx]
    st.session_state[SK_DIFFICULTY] = new_level
    return new_level


def mastery_color(pct: int) -> str:
    if pct >= MASTERY_THRESHOLD:
        return "#1D9E75"
    elif pct >= 40:
        return "#BA7517"
    else:
        return "#888780"


def diff_color(diff: str) -> tuple[str, str]:
    """Returns (bg, fg) for a difficulty badge."""
    return {
        "beginner":     ("rgba(29,158,117,0.12)",  "#1D9E75"),
        "intermediate": ("rgba(186,117,23,0.12)",  "#BA7517"),
        "advanced":     ("rgba(216,90,48,0.12)",   "#D85A30"),
    }.get(diff.lower(), ("rgba(128,128,128,0.12)", "#888780"))


def build_tutor_system_prompt(topic: str, course: str, level: str) -> str:
    return f"""You are GuruAI, a warm and expert AI tutor.
You are currently teaching: "{topic}" as part of the course "{course}".
The student's level is: {level}.

Your teaching style:
- Start with a clear, simple explanation suited to the student's level.
- Use analogies, examples, and step-by-step breakdowns.
- When explaining code, always include working examples.
- Encourage the student and celebrate correct understanding.
- If the student is confused, try a different approach or simpler language.
- Keep responses focused — don't overwhelm with too much at once.
- End each response with a gentle question or prompt to check understanding.

Always stay on topic unless the student asks to switch."""


def generate_practice_questions(
    topic: str,
    course: str,
    difficulty: str,
    n: int = DEFAULT_QUESTIONS_PER_QUIZ,
    q_types: list[str] | None = None,
) -> list[dict]:
    """Ask llama3.2 to generate n practice questions for the topic."""
    if q_types is None:
        q_types = ["MCQ", "Short Answer"]

    system = (
        "You are an expert question designer. "
        "Respond ONLY with valid JSON — no explanation, no markdown fences."
    )
    prompt = f"""
Generate {n} practice questions on: "{topic}" (from the course "{course}").
Difficulty level: {difficulty}.
Question types to include: {', '.join(q_types)}.

Return a JSON array:
[
  {{
    "id": 1,
    "type": "MCQ",
    "difficulty": "{difficulty.lower()}",
    "question": "...",
    "options": ["A", "B", "C", "D"],
    "answer": "A",
    "explanation": "..."
  }},
  {{
    "id": 2,
    "type": "Short Answer",
    "difficulty": "{difficulty.lower()}",
    "question": "...",
    "options": [],
    "answer": "Expected answer or key points",
    "explanation": "..."
  }}
]

Rules:
- MCQ must have exactly 4 options; answer must match one option exactly.
- Short Answer: leave options as empty list [].
- Fill in the Blank: use ___ in the question for the blank; answer is the word/phrase.
- Keep questions specific to "{topic}".
- Vary question style across the set.
"""
    try:
        result = generate_json(prompt, system_prompt=system)
        if isinstance(result, list):
            valid = []
            for q in result:
                if all(k in q for k in ["question", "answer", "explanation"]):
                    q.setdefault("id",      len(valid) + 1)
                    q.setdefault("type",    "MCQ")
                    q.setdefault("options", [])
                    q.setdefault("difficulty", difficulty.lower())
                    valid.append(q)
            return valid[:n]
    except Exception as e:
        st.warning(f"Question generation issue: {e}")
    return []


def auto_grade_short_answer(
    question: str,
    user_answer: str,
    expected: str,
    topic: str,
) -> dict:
    """Ask llama3.2 to grade a short-answer response."""
    system = (
        "You are a strict but fair examiner. "
        "Respond ONLY with valid JSON — no explanation, no markdown fences."
    )
    prompt = f"""
Topic: "{topic}"
Question: "{question}"
Expected answer / key points: "{expected}"
Student's answer: "{user_answer}"

Grade this response and return JSON:
{{
  "score": <0–100 integer>,
  "is_correct": <true if score >= 60>,
  "feedback": "Short, constructive feedback (1–2 sentences)",
  "correct_answer": "The ideal complete answer"
}}
"""
    try:
        result = generate_json(prompt, system_prompt=system)
        if isinstance(result, dict) and "score" in result:
            return result
    except Exception:
        pass
    # Fallback: simple keyword match
    overlap = sum(1 for w in expected.lower().split() if w in user_answer.lower())
    score   = min(100, int((overlap / max(len(expected.split()), 1)) * 100))
    return {
        "score":        score,
        "is_correct":   score >= 60,
        "feedback":     "Answer evaluated based on keyword matching.",
        "correct_answer": expected,
    }


st.markdown('<span class="step-badge">STEP 5 OF 5</span>', unsafe_allow_html=True)
st.title("Interactive Learning")
st.caption(f"Course: **{course}**")

all_topic_names = [t["topic"] for t in path]
current_topic   = st.session_state.get(SK_TOPIC)

col_sel, col_mastery = st.columns([3, 1])
with col_sel:
    selected = st.selectbox(
        "Active topic",
        options=all_topic_names,
        index=all_topic_names.index(current_topic) if current_topic in all_topic_names else 0,
        key="_topic_selector",
    )
    if selected != current_topic:
        # Switching topic → clear quiz & chat
        st.session_state[SK_TOPIC]          = selected
        st.session_state[SK_CHAT_HISTORY]   = []
        st.session_state[SK_CURRENT_QUIZ]   = None
        st.session_state[SK_QUIZ_ANSWERS]   = {}
        st.session_state["_quiz_submitted"] = False
        st.session_state["_quiz_score"]     = None
        st.rerun()

    current_topic = selected

with col_mastery:
    mastery = get_topic_mastery(current_topic)
    mc      = mastery_color(mastery)
    st.markdown(f"**Mastery**")
    st.markdown(
        f"<div class='mastery-bar-wrap'>"
        f"<div class='mastery-bar-fill' style='width:{mastery}%; background:{mc};'></div>"
        f"</div>"
        f"<div style='font-size:0.78rem; color:{mc}; font-weight:600'>{mastery}%"
        + (" ✅ Mastered!" if mastery >= MASTERY_THRESHOLD else "")
        + "</div>",
        unsafe_allow_html=True,
    )

st.divider()


tab_chat, tab_quiz, tab_doubt = st.tabs([
    "💬  Tutor Chat",
    "📝  Practice Quiz",
    "🙋  Ask a Doubt",
])


with tab_chat:
    st.markdown(f"### 🎓 Learning: **{current_topic}**")

    level       = st.session_state.get(SK_LEVEL, "Beginner")
    chat_history = st.session_state.get(SK_CHAT_HISTORY, [])

    # Auto-open with an introduction if chat is empty
    if not chat_history:
        with st.spinner("GuruAI is preparing your lesson..."):
            intro_messages = [
                {
                    "role": "user",
                    "content": f"Please introduce and explain '{current_topic}' to me. Start from the basics.",
                }
            ]
            system = build_tutor_system_prompt(current_topic, course, level)
            intro  = ""
            for token in chat_stream(intro_messages, system_prompt=system):
                intro += token

        chat_history = [
            {"role": "user",      "content": f"Explain '{current_topic}' to me."},
            {"role": "assistant", "content": intro},
        ]
        st.session_state[SK_CHAT_HISTORY] = chat_history

    chat_container = st.container()
    with chat_container:
        for msg in chat_history:
            if msg["role"] == "user":
                st.markdown(
                    f"<div class='chat-role'>YOU</div>"
                    f"<div class='chat-user'>{msg['content']}</div>",
                    unsafe_allow_html=True,
                )
            else:
                st.markdown(
                    f"<div class='chat-role'>GURU AI</div>"
                    f"<div class='chat-ai'>{msg['content']}</div>",
                    unsafe_allow_html=True,
                )

    st.markdown("")

    col_input, col_clear = st.columns([5, 1])
    with col_input:
        user_input = st.chat_input(
            placeholder=f"Ask anything about {current_topic}...",
            key="chat_input_box",
        )
    with col_clear:
        st.markdown("<br>", unsafe_allow_html=True)
        if st.button("🗑️ Clear", use_container_width=True, key="clear_chat"):
            st.session_state[SK_CHAT_HISTORY] = []
            st.rerun()

    if user_input:
        chat_history.append({"role": "user", "content": user_input})
        st.session_state[SK_CHAT_HISTORY] = chat_history

        system   = build_tutor_system_prompt(current_topic, course, level)
        messages = [{"role": m["role"], "content": m["content"]} for m in chat_history]

        with st.spinner("GuruAI is thinking..."):
            response = ""
            for token in chat_stream(messages, system_prompt=system):
                response += token

        chat_history.append({"role": "assistant", "content": response})
        st.session_state[SK_CHAT_HISTORY] = chat_history
        st.rerun()

    # Quick-action prompt buttons
    st.markdown("**Quick prompts:**")
    qp_cols = st.columns(4)
    quick_prompts = [
        ("🔁 Simpler explanation",   f"Can you explain '{current_topic}' in simpler terms with a basic analogy?"),
        ("💡 Give an example",       f"Give me a concrete real-world example of '{current_topic}'."),
        ("⚙️ Show code",             f"Show me a working code example for '{current_topic}'."),
        ("📋 Key points summary",    f"Give me a bullet-point summary of the most important things to remember about '{current_topic}'."),
    ]
    for col, (label, prompt) in zip(qp_cols, quick_prompts):
        with col:
            if st.button(label, use_container_width=True, key=f"qp_{label}"):
                chat_history.append({"role": "user", "content": prompt})
                system   = build_tutor_system_prompt(current_topic, course, level)
                messages = [{"role": m["role"], "content": m["content"]} for m in chat_history]
                with st.spinner("GuruAI is thinking..."):
                    response = ""
                    for token in chat_stream(messages, system_prompt=system):
                        response += token
                chat_history.append({"role": "assistant", "content": response})
                st.session_state[SK_CHAT_HISTORY] = chat_history
                st.rerun()


with tab_quiz:
    st.markdown(f"### 📝 Practice: **{current_topic}**")

    difficulty    = st.session_state.get(SK_DIFFICULTY, "Beginner")
    current_quiz  = st.session_state.get(SK_CURRENT_QUIZ)
    quiz_answers  = st.session_state.get(SK_QUIZ_ANSWERS, {})
    quiz_submitted = st.session_state.get("_quiz_submitted", False)
    quiz_score     = st.session_state.get("_quiz_score", None)

    if not current_quiz or quiz_submitted:
        col_gen_opts1, col_gen_opts2, col_gen_opts3 = st.columns(3)
        with col_gen_opts1:
            q_count = st.slider("Number of questions", 3, 10, DEFAULT_QUESTIONS_PER_QUIZ, key="q_count")
        with col_gen_opts2:
            q_types = st.multiselect(
                "Question types",
                ["MCQ", "Short Answer", "Fill in the Blank"],
                default=["MCQ"],
                key="q_types",
            )
        with col_gen_opts3:
            override_diff = st.selectbox(
                "Difficulty",
                DIFFICULTY_LEVELS,
                index=DIFFICULTY_LEVELS.index(difficulty) if difficulty in DIFFICULTY_LEVELS else 0,
                key="override_diff",
            )

        if st.button("🎲 Generate Practice Questions", type="primary", use_container_width=True):
            if not q_types:
                st.warning("Select at least one question type.", icon="⚠️")
            else:
                with st.spinner(f"llama3.2 is generating {q_count} questions on {current_topic}..."):
                    quiz = generate_practice_questions(
                        topic      = current_topic,
                        course     = course,
                        difficulty = override_diff,
                        n          = q_count,
                        q_types    = q_types,
                    )
                if quiz:
                    st.session_state[SK_CURRENT_QUIZ]   = quiz
                    st.session_state[SK_QUIZ_ANSWERS]   = {}
                    st.session_state["_quiz_submitted"] = False
                    st.session_state["_quiz_score"]     = None
                    st.rerun()
                else:
                    st.error("Failed to generate questions. Check Ollama is running.", icon="❌")

    if current_quiz and not quiz_submitted:
        st.markdown(f"**{len(current_quiz)} questions · {difficulty} difficulty**")
        st.caption("Answer all questions, then submit.")

        short_answers: dict[str, str] = {}

        with st.form("practice_form"):
            for q in current_quiz:
                qid   = str(q["id"])
                qtype = q.get("type", "MCQ")
                db, df = diff_color(q.get("difficulty", "intermediate"))

                st.markdown(
                    f"<div class='q-card'>"
                    f"<div class='q-meta'>Q{q['id']} · "
                    f"<span class='diff-badge' style='background:{db}; color:{df};'>{qtype}</span>"
                    f"</div>"
                    f"<div class='q-text'>{q['question']}</div>"
                    f"</div>",
                    unsafe_allow_html=True,
                )

                if qtype == "MCQ" and q.get("options"):
                    choice = st.radio(
                        f"q_{qid}",
                        options=q["options"],
                        index=None,
                        label_visibility="collapsed",
                        key=f"prac_radio_{qid}",
                    )
                    if choice:
                        quiz_answers[qid] = choice
                else:
                    # Short answer / fill in the blank
                    ans = st.text_input(
                        "Your answer:",
                        key=f"prac_text_{qid}",
                        placeholder="Type your answer here…",
                    )
                    if ans:
                        short_answers[qid] = ans

                st.markdown("---")

            submitted = st.form_submit_button(
                "✅ Submit & Grade",
                type="primary",
                use_container_width=True,
            )

        if submitted:
            # Merge text answers
            all_answers = {**quiz_answers, **short_answers}
            unanswered  = [q["id"] for q in current_quiz if str(q["id"]) not in all_answers]
            if unanswered:
                st.warning(
                    f"Please answer all questions. Missing: Q{', Q'.join(str(i) for i in unanswered)}",
                    icon="⚠️",
                )
            else:
                # Grade each question
                total_score = 0
                grading_results = {}
                for q in current_quiz:
                    qid   = str(q["id"])
                    ua    = all_answers.get(qid, "")
                    qtype = q.get("type", "MCQ")

                    if qtype == "MCQ":
                        is_correct = (ua == q["answer"])
                        grading_results[qid] = {
                            "score":        100 if is_correct else 0,
                            "is_correct":   is_correct,
                            "feedback":     "Correct!" if is_correct else f"The correct answer is: {q['answer']}",
                            "correct_answer": q["answer"],
                            "user_answer":  ua,
                        }
                        if is_correct:
                            total_score += 100
                    else:
                        with st.spinner(f"Grading Q{q['id']}..."):
                            grade = auto_grade_short_answer(
                                question = q["question"],
                                user_answer = ua,
                                expected = q["answer"],
                                topic    = current_topic,
                            )
                        grade["user_answer"] = ua
                        grading_results[qid] = grade
                        total_score += grade.get("score", 0)

                avg_score = int(total_score / len(current_quiz))

                # Update mastery & adapt difficulty
                update_mastery(current_topic, avg_score)
                new_diff = adapt_difficulty(avg_score)

                st.session_state[SK_QUIZ_ANSWERS]   = all_answers
                st.session_state["_quiz_submitted"] = True
                st.session_state["_quiz_score"]     = avg_score
                st.session_state["_grading"]        = grading_results
                st.session_state["_new_difficulty"] = new_diff
                st.rerun()

    if current_quiz and quiz_submitted and quiz_score is not None:
        avg_score    = quiz_score
        mc           = mastery_color(avg_score)
        new_mastery  = get_topic_mastery(current_topic)
        new_diff     = st.session_state.get("_new_difficulty", difficulty)
        grading      = st.session_state.get("_grading", {})

        # Score hero
        st.markdown("## 🎯 Results")
        col_sc, col_ms, col_df = st.columns(3)
        with col_sc:
            st.metric("Quiz Score", f"{avg_score}%")
            st.markdown(
                f"<div class='mastery-bar-wrap'>"
                f"<div class='mastery-bar-fill' style='width:{avg_score}%; background:{mc};'></div>"
                f"</div>",
                unsafe_allow_html=True,
            )
        with col_ms:
            nm_color = mastery_color(new_mastery)
            st.metric("Topic Mastery", f"{new_mastery}%")
            st.markdown(
                f"<div class='mastery-bar-wrap'>"
                f"<div class='mastery-bar-fill' style='width:{new_mastery}%; background:{nm_color};'></div>"
                f"</div>",
                unsafe_allow_html=True,
            )
        with col_df:
            st.metric("Next Difficulty", new_diff)
            if avg_score >= MASTERY_THRESHOLD:
                st.success("Excellent! Difficulty raised. 🚀", icon="✅")
            elif avg_score < FAIL_THRESHOLD:
                st.warning("Keep practising — difficulty eased. 💪", icon="⚠️")
            else:
                st.info("Good effort! Keep it up.", icon="ℹ️")

        if new_mastery >= MASTERY_THRESHOLD:
            st.success(
                f"🏆 **Topic Mastered!** You've mastered **{current_topic}**. "
                "Head to your Learning Path to pick the next topic.",
                icon="🎓",
            )

        st.divider()

        # Question-by-question review
        st.markdown("### 📋 Answer Review")
        for q in current_quiz:
            qid    = str(q["id"])
            grade  = grading.get(qid, {})
            ok     = grade.get("is_correct", False)
            icon   = "✅" if ok else "❌"
            db, df = diff_color(q.get("difficulty", "intermediate"))

            with st.expander(f"{icon} Q{q['id']} — {q['question'][:70]}…"):
                st.markdown(f"**Question:** {q['question']}")
                st.markdown(f"**Your answer:** {grade.get('user_answer', '—')}")
                st.markdown(f"**Correct answer:** {grade.get('correct_answer', q['answer'])}")
                if q.get("options"):
                    st.markdown("**Options:**")
                    for opt in q["options"]:
                        marker = "✅" if opt == q["answer"] else (
                                 "❌" if opt == grade.get("user_answer") and not ok else "·")
                        st.markdown(f"  {marker} {opt}")
                st.info(grade.get("feedback", ""), icon="💬")
                st.markdown(f"**Explanation:** {q.get('explanation', '')}")

        st.divider()
        col_retry, col_new = st.columns(2)
        with col_retry:
            if st.button("🔄 Retry same questions", use_container_width=True):
                st.session_state[SK_QUIZ_ANSWERS]   = {}
                st.session_state["_quiz_submitted"] = False
                st.session_state["_quiz_score"]     = None
                st.session_state["_grading"]        = {}
                st.rerun()
        with col_new:
            if st.button("🎲 Generate new questions", type="primary", use_container_width=True):
                st.session_state[SK_CURRENT_QUIZ]   = None
                st.session_state[SK_QUIZ_ANSWERS]   = {}
                st.session_state["_quiz_submitted"] = False
                st.session_state["_quiz_score"]     = None
                st.session_state["_grading"]        = {}
                st.rerun()


with tab_doubt:
    st.markdown(f"### 🙋 Doubt Resolver — **{current_topic}**")
    st.caption(
        "Ask any specific doubt or question. GuruAI will give you a focused answer "
        "without adding it to your main chat history."
    )

    doubt_input = st.text_area(
        "Your doubt or question:",
        placeholder=(
            f"e.g. 'I don't understand how {current_topic} works in practice. "
            "Can you explain with a simple example?'"
        ),
        height=100,
        key="doubt_input",
    )

    col_ask, col_style = st.columns([2, 1])
    with col_style:
        explain_style = st.selectbox(
            "Explain as if I'm…",
            ["a complete beginner", "a student", "a professional", "a 5-year-old"],
            key="explain_style",
        )

    with col_ask:
        st.markdown("<br>", unsafe_allow_html=True)
        ask_btn = st.button("💡 Resolve Doubt", type="primary", use_container_width=True)

    if ask_btn:
        if not doubt_input.strip():
            st.warning("Please type your doubt first.", icon="⚠️")
        else:
            system = f"""You are GuruAI, an expert tutor for "{course}".
The student is asking about: "{current_topic}".
Explain as if talking to {explain_style}.
Be concise, clear, and use examples where helpful.
Focus only on answering the specific question asked."""

            messages = [{"role": "user", "content": doubt_input}]

            with st.spinner("GuruAI is resolving your doubt..."):
                answer = ""
                for token in chat_stream(messages, system_prompt=system):
                    answer += token

            st.divider()
            st.markdown("#### 💡 GuruAI's Answer")
            st.markdown(
                f"<div class='chat-ai'>{answer}</div>",
                unsafe_allow_html=True,
            )

            # Offer to add to main chat
            if st.button("➕ Add this to my Tutor Chat", key="add_to_chat"):
                history = st.session_state.get(SK_CHAT_HISTORY, [])
                history.append({"role": "user",      "content": doubt_input})
                history.append({"role": "assistant", "content": answer})
                st.session_state[SK_CHAT_HISTORY] = history
                st.success("Added to your Tutor Chat!", icon="✅")


with st.sidebar:
    st.markdown("### 📚 Learning Status")
    topic   = st.session_state.get(SK_TOPIC, "None")
    mastery = get_topic_mastery(topic) if topic else 0
    mc      = mastery_color(mastery)

    st.markdown(f"**Topic:** {topic}")
    st.markdown(
        f"<div class='mastery-bar-wrap'>"
        f"<div class='mastery-bar-fill' style='width:{mastery}%; background:{mc};'></div>"
        f"</div>"
        f"<div style='font-size:0.75rem; color:{mc}'>{mastery}% mastery</div>",
        unsafe_allow_html=True,
    )
    st.divider()

    diff = st.session_state.get(SK_DIFFICULTY, "Beginner")
    st.markdown(f"**Difficulty:** {diff}")
    st.markdown(f"**Level:** {st.session_state.get(SK_LEVEL, 'Beginner')}")
    st.divider()

    # Quick topic jump
    st.markdown("**Jump to topic:**")
    jump = st.selectbox(
        "topic_jump",
        options=all_topic_names,
        index=all_topic_names.index(current_topic) if current_topic in all_topic_names else 0,
        label_visibility="collapsed",
        key="sidebar_topic_jump",
    )
    if st.button("Go →", use_container_width=True, key="sidebar_jump_btn"):
        if jump != st.session_state.get(SK_TOPIC):
            st.session_state[SK_TOPIC]          = jump
            st.session_state[SK_CHAT_HISTORY]   = []
            st.session_state[SK_CURRENT_QUIZ]   = None
            st.session_state[SK_QUIZ_ANSWERS]   = {}
            st.session_state["_quiz_submitted"] = False
            st.session_state["_quiz_score"]     = None
            st.rerun()