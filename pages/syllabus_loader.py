"""
GuruAI - Step 2: Syllabus Loader
Lets the student either use a pre-built topic list for their course,
or upload their own PDF/image syllabus which llama3.2 will parse into
a structured topic tree.
"""

import io
import json
import tempfile
import os

import streamlit as st
from PIL import Image

from config import (
    APP_ICON,
    SK_COURSE, SK_SYLLABUS, SK_LEARNING_PATH,
    SK_CHAT_HISTORY, SK_PROGRESS,
)
from core.llm_client import generate_json, is_ollama_running
from ui_helpers import load_global_css

st.set_page_config(
    page_title="Syllabus Loader · GuruAI",
    page_icon=APP_ICON,
    layout="wide",
)

load_global_css()


if not is_ollama_running():
    st.error("Ollama is not running. Start it with `ollama serve`.", icon="🔴")
    st.stop()

selected_course = st.session_state.get(SK_COURSE)
if not selected_course:
    st.warning("No course selected yet. Go to **Step 1 · Course Selection** first.", icon="⚠️")
    st.stop()


# A reasonable default topic list per course — AI will expand these
BUILTIN_SYLLABI: dict[str, list[dict]] = {
    "Python": [
        {"unit": "Python Basics",           "topics": ["Variables & Data Types", "Operators", "Input/Output", "Type Casting"]},
        {"unit": "Control Flow",             "topics": ["if/elif/else", "for loops", "while loops", "break & continue"]},
        {"unit": "Functions",               "topics": ["Defining functions", "Arguments & return values", "Lambda", "Recursion"]},
        {"unit": "Data Structures",         "topics": ["Lists", "Tuples", "Dictionaries", "Sets"]},
        {"unit": "OOP",                     "topics": ["Classes & objects", "Inheritance", "Polymorphism", "Encapsulation"]},
        {"unit": "File Handling",           "topics": ["Reading files", "Writing files", "CSV & JSON", "Exception handling"]},
        {"unit": "Libraries & Modules",    "topics": ["pip & venv", "os & sys", "math & random", "datetime"]},
        {"unit": "Advanced Python",        "topics": ["Generators", "Decorators", "Context managers", "Comprehensions"]},
    ],
    "Data Science & ML": [
        {"unit": "Math Foundations",        "topics": ["Linear Algebra", "Statistics", "Probability", "Calculus basics"]},
        {"unit": "Python for Data Science", "topics": ["NumPy", "Pandas", "Matplotlib", "Seaborn"]},
        {"unit": "Machine Learning",        "topics": ["Regression", "Classification", "Clustering", "Evaluation metrics"]},
        {"unit": "Deep Learning",           "topics": ["Neural Networks", "CNNs", "RNNs", "Transfer Learning"]},
        {"unit": "Model Deployment",        "topics": ["Pickle & joblib", "Flask API", "Streamlit apps", "Docker basics"]},
    ],
    "JEE Mains & Advanced": [
        {"unit": "Physics",    "topics": ["Mechanics", "Thermodynamics", "Waves & Optics", "Electrostatics", "Modern Physics"]},
        {"unit": "Chemistry",  "topics": ["Physical Chemistry", "Organic Chemistry", "Inorganic Chemistry", "Coordination Compounds"]},
        {"unit": "Mathematics","topics": ["Algebra", "Trigonometry", "Calculus", "Coordinate Geometry", "Vectors & 3D"]},
    ],
    "NEET": [
        {"unit": "Biology",   "topics": ["Cell Biology", "Genetics", "Human Physiology", "Plant Physiology", "Ecology"]},
        {"unit": "Physics",   "topics": ["Mechanics", "Optics", "Electrostatics", "Modern Physics"]},
        {"unit": "Chemistry", "topics": ["Organic Chemistry", "Inorganic Chemistry", "Physical Chemistry"]},
    ],
    "DSA & System Design": [
        {"unit": "Arrays & Strings",    "topics": ["Two pointers", "Sliding window", "Prefix sums", "Matrix problems"]},
        {"unit": "Linked Lists",        "topics": ["Singly & Doubly", "Fast & slow pointers", "Reversal", "Merge"]},
        {"unit": "Trees & Graphs",      "topics": ["BST", "DFS & BFS", "Shortest paths", "Topological sort"]},
        {"unit": "Dynamic Programming", "topics": ["Memoisation", "Tabulation", "Knapsack variants", "LCS/LIS"]},
        {"unit": "System Design",       "topics": ["Scalability", "Load balancing", "Databases", "Caching", "Microservices"]},
    ],
}

GENERIC_SYLLABUS = [
    {"unit": "Introduction",      "topics": ["Overview & goals", "Key concepts", "Prerequisites"]},
    {"unit": "Core Concepts",     "topics": ["Fundamentals", "Theory", "Practical application"]},
    {"unit": "Intermediate",      "topics": ["Deeper topics", "Problem solving", "Case studies"]},
    {"unit": "Advanced",          "topics": ["Expert techniques", "Real-world projects", "Best practices"]},
    {"unit": "Review & Practice", "topics": ["Mock tests", "Past questions", "Revision strategy"]},
]


def get_builtin(course: str) -> list[dict] | None:
    for key, val in BUILTIN_SYLLABI.items():
        if key.lower() in course.lower() or course.lower() in key.lower():
            return val
    return None


def extract_text_from_pdf(file_bytes: bytes) -> str:
    """Extract raw text from a PDF using pdfplumber with pypdf fallback."""
    text = ""
    try:
        import pdfplumber
        with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    text += page_text + "\n"
    except Exception:
        try:
            from pypdf import PdfReader
            reader = PdfReader(io.BytesIO(file_bytes))
            for page in reader.pages:
                text += (page.extract_text() or "") + "\n"
        except Exception as e:
            st.error(f"Could not read PDF: {e}")
    return text.strip()


def extract_text_from_image(file_bytes: bytes, mime: str) -> str:
    """Convert an image to base64 and ask llama3.2 to read visible text."""
    import base64
    b64 = base64.b64encode(file_bytes).decode()
    # llama3 vision — describe the text content visible in the syllabus image
    prompt = (
        "This is an image of a course syllabus or study plan. "
        "Please transcribe ALL text you can see in the image exactly as written. "
        "Preserve headings, bullet points, and numbering. "
        "Output only the transcribed text, nothing else."
    )
    # fallback: return a note if llama3.2 vision not available
    try:
        import requests, json as _json
        payload = {
            "model": "llama3.2",
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text",       "text": prompt},
                        {"type": "image_url",  "image_url": f"data:{mime};base64,{b64}"},
                    ],
                }
            ],
            "stream": False,
        }
        r = requests.post("http://localhost:11434/api/chat", json=payload, timeout=60)
        return r.json()["message"]["content"]
    except Exception:
        return ""


def parse_syllabus_with_ai(raw_text: str, course: str) -> list[dict]:
    """
    Ask llama3.2 to convert raw syllabus text into a structured JSON list.
    Returns: [{"unit": "...", "topics": ["...", ...]}, ...]
    """
    system = (
        "You are an expert curriculum designer. "
        "Your job is to parse raw syllabus text and return a structured JSON list. "
        "Respond ONLY with valid JSON — no explanation, no markdown fences."
    )
    prompt = f"""
Course: {course}

Raw syllabus text:
\"\"\"
{raw_text[:4000]}
\"\"\"

Convert this into a JSON list of units with their topics. Use this exact format:
[
  {{
    "unit": "Unit or Chapter Name",
    "topics": ["Topic 1", "Topic 2", "Topic 3"]
  }}
]

Rules:
- Group related topics under logical unit/chapter headings.
- Each unit should have 3–8 topics.
- Keep topic names short (2–6 words).
- If the text is vague, infer sensible topics for the course.
- Return at least 3 units and at most 12 units.
"""
    try:
        result = generate_json(prompt, system_prompt=system)
        if isinstance(result, list) and result:
            return result
    except Exception as e:
        st.warning(f"AI parsing issue: {e}. Falling back to default syllabus.")
    return GENERIC_SYLLABUS


def generate_syllabus_from_name(course: str) -> list[dict]:
    """Generate a syllabus purely from the course name using llama3.2."""
    system = (
        "You are an expert curriculum designer. "
        "Respond ONLY with valid JSON — no explanation, no markdown fences."
    )
    prompt = f"""
Generate a comprehensive, structured syllabus for: "{course}"

Return a JSON list in this exact format:
[
  {{
    "unit": "Unit Name",
    "topics": ["Topic 1", "Topic 2", "Topic 3", "Topic 4"]
  }}
]

Rules:
- 5–10 units covering the full subject from basics to advanced.
- 4–6 topics per unit.
- Topics should be specific and actionable (learnable in 1–2 sessions).
- Progress from beginner concepts to advanced ones.
"""
    try:
        result = generate_json(prompt, system_prompt=system)
        if isinstance(result, list) and result:
            return result
    except Exception:
        pass
    return GENERIC_SYLLABUS


st.markdown('<span class="step-badge">STEP 2 OF 5</span>', unsafe_allow_html=True)
st.title("Load Your Syllabus")
st.caption(f"Setting up the curriculum for **{selected_course}**")
st.divider()

tab_builtin, tab_upload, tab_ai = st.tabs([
    "📚  Use Built-in Syllabus",
    "📄  Upload Your Syllabus",
    "✨  Generate with AI",
])

with tab_builtin:
    builtin = get_builtin(selected_course)

    if builtin:
        st.success(
            f"We have a ready-made syllabus for **{selected_course}**! "
            "You can use it as-is or switch to another tab to upload your own.",
            icon="✅",
        )
        syllabus_to_preview = builtin
        source_label = "Built-in"
    else:
        st.info(
            f"No built-in syllabus for **{selected_course}** yet. "
            "A standard template will be used — or switch to the **Generate with AI** tab "
            "to get a custom syllabus.",
            icon="ℹ️",
        )
        syllabus_to_preview = GENERIC_SYLLABUS
        source_label = "Generic template"

    st.markdown(f"**Preview** <span class='source-tag'>({source_label})</span>", unsafe_allow_html=True)

    for unit in syllabus_to_preview:
        st.markdown(
            f"<div class='unit-box'>"
            f"<div class='unit-title'>📖 {unit['unit']}</div>"
            + "".join(f"<span class='topic-pill'>{t}</span>" for t in unit["topics"])
            + "</div>",
            unsafe_allow_html=True,
        )

    if st.button("Use this syllabus →", type="primary", key="use_builtin"):
        st.session_state[SK_SYLLABUS]       = syllabus_to_preview
        st.session_state[SK_LEARNING_PATH]  = []
        st.session_state[SK_PROGRESS]       = {}
        st.session_state[SK_CHAT_HISTORY]   = []
        st.success("Syllabus saved! Head to **Step 3 · Assessment** in the sidebar.", icon="🎓")


with tab_upload:
    st.markdown(
        "Upload your school/college syllabus, study plan, or textbook index. "
        "**llama3.2** will read and structure it automatically."
    )

    uploaded = st.file_uploader(
        "Drop your syllabus here",
        type=["pdf", "png", "jpg", "jpeg", "webp"],
        help="PDF works best. Images are processed via llama3.2 vision.",
    )

    if uploaded:
        file_bytes = uploaded.read()
        mime       = uploaded.type
        fname      = uploaded.name

        col_prev, col_info = st.columns([1, 2])

        with col_prev:
            if mime == "application/pdf":
                st.markdown(f"**📄 {fname}**")
                st.caption(f"{len(file_bytes) / 1024:.1f} KB · PDF")
            else:
                img = Image.open(io.BytesIO(file_bytes))
                st.image(img, caption=fname, use_container_width=True)

        with col_info:
            st.markdown(f"**File:** {fname}")
            st.markdown(f"**Size:** {len(file_bytes) / 1024:.1f} KB")
            st.markdown(f"**Type:** {mime}")

        st.divider()

        if st.button("🔍 Parse Syllabus with AI", type="primary", key="parse_upload"):
            with st.spinner("Extracting text from your file..."):
                if mime == "application/pdf":
                    raw_text = extract_text_from_pdf(file_bytes)
                else:
                    raw_text = extract_text_from_image(file_bytes, mime)

            if not raw_text.strip():
                st.error(
                    "Could not extract text from this file. "
                    "Try a clearer image or a text-based PDF.",
                    icon="❌",
                )
            else:
                with st.spinner("llama3.2 is structuring your syllabus..."):
                    parsed = parse_syllabus_with_ai(raw_text, selected_course)

                st.success(f"Parsed {len(parsed)} units from your file!", icon="✅")

                # Preview
                st.markdown("**Structured syllabus:**")
                for unit in parsed:
                    st.markdown(
                        f"<div class='unit-box'>"
                        f"<div class='unit-title'>📖 {unit['unit']}</div>"
                        + "".join(f"<span class='topic-pill'>{t}</span>" for t in unit["topics"])
                        + "</div>",
                        unsafe_allow_html=True,
                    )

                if st.button("Use this syllabus →", type="primary", key="use_uploaded"):
                    st.session_state[SK_SYLLABUS]      = parsed
                    st.session_state[SK_LEARNING_PATH] = []
                    st.session_state[SK_PROGRESS]      = {}
                    st.session_state[SK_CHAT_HISTORY]  = []
                    st.success(
                        "Syllabus saved! Head to **Step 3 · Assessment** in the sidebar.",
                        icon="🎓",
                    )


with tab_ai:
    st.markdown(
        "No syllabus to upload? Let **llama3.2** generate a comprehensive, "
        "structured curriculum just for your course."
    )

    custom_course_input = st.text_input(
        "Course / topic name",
        value=selected_course,
        placeholder="e.g. Machine Learning, Class 10 Science, UPSC History",
        help="You can modify the course name or be more specific.",
    )

    col_opts1, col_opts2 = st.columns(2)
    with col_opts1:
        depth = st.selectbox(
            "Depth",
            ["Beginner-friendly", "Standard", "In-depth / Competitive"],
            index=1,
        )
    with col_opts2:
        num_units = st.slider("Approx. number of units", 4, 12, 7)

    if st.button("✨ Generate Syllabus", type="primary", key="gen_ai"):
        if not custom_course_input.strip():
            st.warning("Please enter a course name.")
        else:
            with st.spinner(f"llama3.2 is building your {custom_course_input} curriculum..."):
                system = (
                    "You are an expert curriculum designer. "
                    "Respond ONLY with valid JSON — no explanation, no markdown fences."
                )
                prompt = f"""
Generate a {depth.lower()} syllabus for: "{custom_course_input}"
Target approximately {num_units} units.

Return a JSON list:
[
  {{
    "unit": "Unit Name",
    "topics": ["Topic 1", "Topic 2", "Topic 3", "Topic 4", "Topic 5"]
  }}
]

Rules:
- Progress logically from foundational to advanced topics.
- Topics should be specific and learnable in 1–2 study sessions.
- Cover the subject comprehensively.
"""
                try:
                    generated = generate_json(prompt, system_prompt=system)
                    if not isinstance(generated, list):
                        raise ValueError("Not a list")
                except Exception as e:
                    st.warning(f"Generation hiccup ({e}), using fallback.")
                    generated = generate_syllabus_from_name(custom_course_input)

            st.success(f"Generated {len(generated)} units!", icon="✨")

            # Store temporarily so user can review before confirming
            st.session_state["_ai_generated_syllabus"] = generated

    # Show preview + confirm if we have a generated syllabus
    if "_ai_generated_syllabus" in st.session_state:
        generated = st.session_state["_ai_generated_syllabus"]
        st.markdown("**Generated syllabus — review before saving:**")

        for unit in generated:
            st.markdown(
                f"<div class='unit-box'>"
                f"<div class='unit-title'>📖 {unit['unit']}</div>"
                + "".join(f"<span class='topic-pill'>{t}</span>" for t in unit["topics"])
                + "</div>",
                unsafe_allow_html=True,
            )

        col_save, col_regen = st.columns([2, 1])
        with col_save:
            if st.button("Use this syllabus →", type="primary", key="use_generated"):
                st.session_state[SK_SYLLABUS]      = generated
                st.session_state[SK_LEARNING_PATH] = []
                st.session_state[SK_PROGRESS]      = {}
                st.session_state[SK_CHAT_HISTORY]  = []
                del st.session_state["_ai_generated_syllabus"]
                st.success(
                    "Syllabus saved! Head to **Step 3 · Assessment** in the sidebar.",
                    icon="🎓",
                )
        with col_regen:
            if st.button("🔄 Regenerate", key="regen"):
                del st.session_state["_ai_generated_syllabus"]
                st.rerun()


with st.sidebar:
    st.markdown("### 📋 Syllabus Status")
    syllabus = st.session_state.get(SK_SYLLABUS)
    if syllabus:
        total_topics = sum(len(u["topics"]) for u in syllabus)
        st.success(f"✅ Loaded — {len(syllabus)} units · {total_topics} topics")
        st.divider()
        for unit in syllabus:
            st.markdown(f"**{unit['unit']}**")
            for t in unit["topics"]:
                st.markdown(f"  · {t}")
    else:
        st.info(f"Course: **{selected_course}**")
        st.caption("No syllabus loaded yet. Choose a tab above.")