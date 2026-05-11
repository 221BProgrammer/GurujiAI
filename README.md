# 🎓 GuruAI — Your Personalised AI Tutor

![Python](https://img.shields.io/badge/Python-3.10%2B-blue?style=flat-square&logo=python)
![Streamlit](https://img.shields.io/badge/Streamlit-1.35%2B-red?style=flat-square&logo=streamlit)
![Ollama](https://img.shields.io/badge/Ollama-llama3-black?style=flat-square)
![Status](https://img.shields.io/badge/Status-Active-brightgreen?style=flat-square)

> A fully local, private AI-powered tutoring platform built with **Streamlit** and **Ollama (llama3)**.  
> No internet required. No API costs. Everything runs on your own laptop.

---

## 📌 Table of Contents

- [Overview](#-overview)
- [Who This Helps](#-who-this-helps)
- [Features](#-features)
- [Architecture](#-architecture)
- [Project Structure](#-project-structure)
- [Installation](#-installation)
- [How to Run](#-how-to-run)
- [How It Works](#-how-it-works)
- [Adaptive Learning Engine](#-adaptive-learning-engine)
- [Question Types](#-question-types)
- [Syllabus Loader](#-syllabus-loader)
- [Progress Tracking](#-progress-tracking)
- [Theme & Design](#-theme--design)
- [Known Limitations](#-known-limitations)
- [Contributing](#-contributing)
- [License](#-license)
- [Acknowledgements](#-acknowledgements)

---

## 🧭 Overview

GuruAI is a **fully local, private AI tutoring platform** that runs entirely on your own machine. It uses **llama3 via Ollama** to power intelligent tutoring conversations, adaptive assessments, personalised learning paths, and automatic question generation — all without sending a single byte of your data to the internet.

The platform supports any subject — from Class 6 Mathematics to JEE preparation to Python programming to UPSC history — and adapts in real time to each student's performance level.

---

## 👥 Who This Helps

| User | Core Need | How GuruAI Helps |
|---|---|---|
| **School Students (Class 1–12)** | Structured learning at their own pace | Built-in syllabi, adaptive quizzes, AI explanations |
| **Competitive Exam Aspirants** | JEE, NEET, UPSC, GMAT, GRE preparation | Topic-wise mastery tracking, practice question banks |
| **Programming Learners** | Python, Java, C++, Web Dev, Data Science | Code-based questions, AI code explanation, debug exercises |
| **Professional Learners** | MBA, Law, Medicine, Engineering concepts | Custom syllabus upload, AI tutor for any topic |
| **Hobby Learners** | Music, Art, Language, Photography | AI-generated syllabi, conversational learning |
| **Teachers & Parents** | Monitor student progress | Teacher/parent dashboard with exportable reports |

---

## ✨ Features

### 📚 Course Selection
Choose from 5 broad categories with dozens of specific courses:
- 🏫 School Education (Class 1–12)
- 🏆 Competitive Exams (JEE, NEET, UPSC, GMAT, GRE, CAT)
- 💻 Programming (Python, Java, C++, Web Dev, Data Science, DSA)
- 🎓 Professional (MBA, Law, Medical Sciences, Engineering)
- 🎨 Hobby & Skills (Music, Art, Language Learning, Photography)

### 📄 Syllabus Loader
Three ways to load your curriculum:
- **Built-in syllabi** — instant ready-made topic lists for popular courses
- **Upload your own** — PDF or image syllabus parsed by llama3 into a structured topic tree
- **AI-generated** — llama3 generates a complete curriculum from just the course name

### 🎯 Pre-Assessment Quiz
- Diagnostic MCQ quiz spanning beginner → intermediate → advanced difficulty
- Detects the student's level automatically (Beginner, Elementary, Intermediate, Advanced, Expert)
- Per-difficulty breakdown (e.g. scored 90% on beginner, 60% on intermediate → placed at Intermediate)
- Skip option for students who already know their level

### 🗺️ Personalised Learning Path
- Flat ordered topic roadmap generated from the syllabus and detected level
- Higher-level students auto-skip early topics (Advanced students start from 1/3 through the syllabus)
- Reorder by weakness, quick-wins, or sequential mode
- AI-optimised path that respects prerequisite relationships between topics
- Milestone detection (first topic mastered, 25%/50%/75%/100% course completion)

### 💬 AI Tutor Chat
- Multi-turn streaming chat with llama3 — feels like texting a real tutor
- Auto-generates an introduction when you open a new topic
- Level-aware explanations — vocabulary and depth adjust to Beginner vs Expert
- Quick-prompt buttons: Simpler Explanation, Give an Example, Show Code, Key Points Summary
- Code blocks render with full syntax highlighting

### 📝 Practice Quiz
- AI-generates questions on demand — MCQ, True/False, Fill-in-the-Blank, Short Answer, Code Debug, Code Completion
- Choose number of questions (3–10), question types, and difficulty
- MCQ auto-graded instantly; open-ended answers semantically graded by llama3
- Full question-by-question review with explanations after submission
- Mastery score updated after every quiz using Exponential Moving Average (EMA)
- Difficulty auto-adapts: score ≥ 80% → level up, score < 40% → level down

### 🙋 Doubt Resolver
- Dedicated full-page doubt resolution (separate from tutor chat)
- Choose explanation style: Standard, Simple, Expert, ELI5, With Code Example
- Quick starter buttons pre-fill common question patterns
- Follow-up thread support — full conversation context preserved
- Bookmark important answers for later review
- Export all doubts and answers as a `.txt` file

### 📊 Progress Tracker
- Overall course mastery % with unit-by-unit breakdown
- Topic-level mastery heatmap (Plotly charts)
- Learning velocity tracking — is the student improving or declining per topic?
- Weak spot identification with priority drill list
- Spaced-repetition review schedule (SM-2 inspired intervals: 1, 3, 7, 14, 30 days)
- AI-generated personalised feedback report
- Export progress as JSON or CSV

### 👨‍👩‍👧 Teacher / Parent Dashboard
- Clean printable progress report with student name and grade fields
- Unit-wise performance table
- Strengths vs Needs Attention columns
- Download as `.txt` report

### 🔒 100% Private & Local
- Runs entirely on your machine via Ollama
- No data leaves your laptop
- No API keys needed, no subscriptions, no usage limits
- Works completely offline after the initial model download

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                        GURUAI PLATFORM                      │
├─────────────────────────────────────────────────────────────┤
│  STEP 1: COURSE SELECTION                                   │
│  • School / Competitive / Programming / Professional / Hobby│
├─────────────────────────────────────────────────────────────┤
│  STEP 2: SYLLABUS LOADING                                   │
│  • Built-in → Upload PDF/Image → AI-Generated              │
├─────────────────────────────────────────────────────────────┤
│  STEP 3: PRE-ASSESSMENT                                     │
│  • Diagnostic quiz → Level detection → Path generation     │
├─────────────────────────────────────────────────────────────┤
│  STEP 4: INTERACTIVE LEARNING                              │
│  • AI Tutor Chat → Practice Quiz → Doubt Resolver         │
├─────────────────────────────────────────────────────────────┤
│  STEP 5: PROGRESS TRACKING                                 │
│  • Mastery scores → Adaptive difficulty → Reports         │
└─────────────────────────────────────────────────────────────┘
                            ↕
              ┌─────────────────────────┐
              │   llama3 via Ollama     │
              │   (runs locally)        │
              │   localhost:11434       │
              └─────────────────────────┘
```

---

## 📁 Project Structure

```
guruai/
│
├── app.py                          ← Main Streamlit entry point
├── config.py                       ← All constants, session keys, course list
├── requirements.txt                ← Python dependencies
├── .gitignore                      ← Git ignore rules
├── README.md                       ← This file
│
├── assets/
│   └── style.css                   ← Anime-style calm natural theme (CSS)
│
├── pages/                          ← Streamlit multi-page navigation
│   ├── 1_course_selection.py       ← Step 1: subject & course picker
│   ├── 2_syllabus_loader.py        ← Step 2: PDF upload / AI parse
│   ├── 3_assessment.py             ← Step 3: pre-assessment quiz
│   ├── 4_learning_path.py          ← Step 4: personalised roadmap
│   ├── 5_interactive_learning.py   ← Step 5: AI tutor chat + quizzes
│   ├── 6_progress_tracker.py       ← Step 6: mastery scores & charts
│   ├── 7_doubt_resolver.py         ← Step 7: dedicated doubt Q&A
│   └── 8_dashboard.py              ← Step 8: home overview dashboard
│
├── core/                           ← AI engine — all llama3 logic
│   ├── llm_client.py               ← Ollama API wrapper (chat, stream, JSON)
│   ├── tutor_agent.py              ← Explanations, analogies, code teaching
│   ├── question_generator.py       ← All question types + auto-grader
│   ├── syllabus_parser.py          ← PDF / image / text / URL parsing
│   ├── adaptive_engine.py          ← Mastery scoring, difficulty adaptation
│   ├── assessment_agent.py         ← Diagnostic quiz generation & evaluation
│   └── path_generator.py           ← Learning path generation & management
│
├── utils/                          ← Helpers & utilities
│   ├── session_manager.py          ← Centralised st.session_state management
│   ├── db_manager.py               ← SQLite persistence layer
│   ├── ui_components.py            ← Reusable Streamlit UI components
│   ├── prompt_templates.py         ← All LLM prompts as reusable functions
│   └── file_handler.py             ← File upload, reading, export utilities
│
└── data/                           ← Auto-created at runtime (gitignored)
    ├── guruai.db                   ← SQLite database (auto-created)
    ├── uploads/                    ← Temporary uploaded files
    └── exports/                    ← Generated export files
```

---

## 💻 Installation

### Prerequisites

| Requirement | Version | Notes |
|---|---|---|
| Python | 3.10+ | 3.11 recommended |
| RAM | 8 GB minimum | 16 GB recommended (for LLM) |
| OS | Windows 10+, macOS, Ubuntu | All supported |
| Ollama | Latest | For running llama3 locally |
| Storage | ~5 GB free | For the llama3 model |

### Install Ollama

```bash
# Download from https://ollama.com and install
# Then pull the llama3 model:
ollama pull llama3
```

### Python Setup

```bash
# 1. Clone the repository
git clone https://github.com/221BProgrammer/GuruAI.git
cd GuruAI

# 2. Create a virtual environment
python -m venv .venv

# Windows
.venv\Scripts\activate

# macOS / Linux
source .venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt
```

### Create required data folders

```bash
# Windows
mkdir data
mkdir data\uploads
mkdir data\exports

# macOS / Linux
mkdir -p data/uploads data/exports
```

> The SQLite database (`data/guruai.db`) is created **automatically** on first run — you do not need to create it manually.

---

## 🚀 How to Run

```bash
# Step 1 — Activate your virtual environment
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

# Step 2 — Start Ollama (keep this terminal open)
ollama serve

# Step 3 — In a new terminal, run GuruAI
streamlit run app.py
```

Open your browser at **http://localhost:8501** 🎉

> **Note:** Ollama must be running (`ollama serve`) the entire time you use GuruAI. The app shows a live status indicator in the sidebar.

---

## 🧠 How It Works

```
Student's Level  →  AI Assessment  →  Personalised Learning Path
        ↓
Question  →  AI Explains  →  Generates Practice Problems
        ↓
Progress Tracking  →  Adaptive Difficulty  →  Mastery Achieved
```

All AI processing is handled by **llama3 running locally via Ollama**.
The app communicates with Ollama's REST API at `http://localhost:11434`.

Three types of AI calls are used:

| Function | Used for |
|---|---|
| `chat()` | Multi-turn tutor conversations |
| `chat_stream()` | Streaming token-by-token responses (typewriter effect) |
| `generate_json()` | Structured outputs — quizzes, syllabi, grading results |

---

## 🔬 Adaptive Learning Engine

GuruAI's adaptive engine (`core/adaptive_engine.py`) uses several algorithms:

### Mastery Scoring — Exponential Moving Average (EMA)
```
new_mastery = old_mastery × 0.40 + new_score × 0.60
```
- Recent scores carry more weight than old ones
- One bad attempt doesn't wipe out prior progress
- First attempt gets higher alpha (0.85) — strong initial signal

### Forgetting Curve Decay (Ebbinghaus)
```
decay = e^(-days_since_last / 50)    [clamped at 0.70 minimum]
```
- Mastery gently decreases if the student hasn't practised in days
- 7 days gap → ~10% decay | 30 days → ~20% decay

### Difficulty Adaptation
- Rolling window of last 3 quiz scores averaged
- Avg ≥ 80% → move up one difficulty level 🚀
- Avg < 40% → move down one difficulty level 💪
- Otherwise → stay at current level

### Spaced Repetition
- SM-2 inspired review intervals: `[1, 3, 7, 14, 30]` days
- More mastered attempts → longer interval before next review
- Topics due for review surface automatically in the dashboard

---

## 📝 Question Types

GuruAI can generate 8 types of practice questions:

| Type | Description | Grading |
|---|---|---|
| **MCQ** | 4-option multiple choice with plausible distractors | Exact match |
| **True/False** | ~50/50 split, subtly wrong false statements | Exact match |
| **Fill in the Blank** | Single `___` replaced by key technical term | Case-insensitive match |
| **Short Answer** | "What/How/Why" questions, 1–3 sentence answers | AI semantic grading |
| **Long Answer** | Essay-style with model answer + marking scheme | AI semantic grading |
| **Code Debug** | Broken code with exactly one bug to find and fix | AI code grading |
| **Code Completion** | Partial code with `# TODO` markers to complete | AI code grading |
| **Match the Following** | N pairs with shuffled right column for display | Pair-count scoring |

Weighted scoring: MCQ = 1pt, Short Answer = 2pt, Long Answer/Code = 3pt

---

## 📄 Syllabus Loader

GuruAI can load syllabi from 4 sources:

| Source | How it works |
|---|---|
| **Built-in** | Pre-loaded topic lists for popular courses (Python, JEE, NEET, DSA, etc.) |
| **PDF Upload** | pdfplumber extracts text → llama3 structures it into unit-topic JSON |
| **Image Upload** | llama3 vision reads the image → structures it into JSON |
| **AI Generated** | llama3 generates a full curriculum from just the course name |

The parser auto-detects file type from magic bytes, handles a 3-library PDF fallback chain (pdfplumber → pypdf → PyPDF2), and always falls back to a sensible generic syllabus if parsing fails.

---

## 📊 Progress Tracking

GuruAI tracks progress at three levels:

**Topic level:** mastery %, attempt count, best/avg score, learning velocity, trend
**Unit level:** average mastery, completion %, total attempts
**Course level:** overall completion, strongest/weakest topics, review schedule, AI feedback

Charts available:
- Completion donut chart
- Unit mastery radar chart
- Horizontal bar chart per unit
- Topic-level mastery heatmap
- Quiz score history line chart per topic

---

## 🎨 Theme & Design

GuruAI uses an **anime-style calm natural study theme** inspired by Studio Ghibli aesthetics:

- **Warm parchment** background (`#fdf6ed`) with subtle colour gradients
- **Zen Maru Gothic** display font — rounded, friendly, slightly Japanese aesthetic
- **Nunito** body font — clean, warm, highly readable
- Soft **lavender purple**, **sage green**, and **cherry blossom pink** accent colours
- Smooth hover animations with cubic-bezier transitions
- Floating 🌸 and 🍃 decorative corner elements
- `fadeInUp` page content entrance animation

### Changing the Background Image

Edit `assets/style.css` — just replace the URL on one line:

```css
:root {
    --bg-image-url: url("YOUR_DIRECT_IMAGE_LINK_HERE");
}
```

Good image sources:
- [unsplash.com](https://unsplash.com) — search "anime study room", "cozy room", "ghibli"
- [wallhaven.cc](https://wallhaven.cc) — search "lofi", "study room"

### Adjusting Overlay Opacity

In `style.css`, change the alpha value in the overlay gradient:
- `rgba(..., 0.90)` — heavy overlay, very readable text, image barely visible
- `rgba(..., 0.75)` — balanced *(default)*
- `rgba(..., 0.55)` — light overlay, image dominates

---

## ⚠️ Known Limitations

### AI / LLM
- llama3 occasionally wraps JSON output in markdown fences — `generate_json()` auto-strips these, but very rarely a response may fail to parse and fall back to a default
- First response after starting Ollama may take 10–30 seconds as the model loads into memory
- Code questions work best in Python — the model is less reliable for niche languages like Haskell or Assembly

### Syllabus Parsing
- Image-based syllabi require llama3 vision capability — if your llama3 build doesn't support vision, image upload falls back to AI generation from the course name
- PDFs with security/DRM restrictions cannot be parsed — use PDF print-to-PDF first to remove restrictions
- Very long PDFs (100+ pages) are truncated to the first 6,000 characters for the AI prompt

### Progress & Mastery
- Study streak tracking uses session-level heuristics — for accurate streak tracking, ensure the SQLite DB integration via `db_manager.py` is active
- Spaced repetition intervals are approximate — the system estimates days since last attempt from attempt count rather than real calendar dates unless the DB integration is active

### Platform
- The `background-attachment: fixed` CSS property (parallax background) does not work inside Streamlit's iframe on some browsers — the image still displays, just without the parallax effect
- Mobile layout is functional but not fully optimised — some chart widths may overflow on very narrow screens

---

## 🤝 Contributing

Contributions are welcome! Especially in these areas:

- More built-in syllabi for popular Indian exams (GATE, CAT, UPSC optionals)
- Voice-based tutor interaction (Whisper input → llama3 → TTS output)
- Better mobile layout optimisation
- Unit tests for `adaptive_engine.py` and `question_generator.py`
- Support for additional local models (Mistral, Gemma, Phi)

To contribute:

```bash
# 1. Fork the repository
git fork https://github.com/221BProgrammer/GuruAI

# 2. Create your feature branch
git checkout -b feature/your-feature-name

# 3. Make your changes and commit
git commit -m "Add: description of your change"

# 4. Push and open a Pull Request
git push origin feature/your-feature-name
```

Please open an issue first for major changes so we can discuss the approach.

---

## 📦 Tech Stack

| Layer | Technology |
|---|---|
| **Frontend** | Streamlit 1.35+ |
| **AI Model** | llama3 via Ollama (local) |
| **Database** | SQLite (`data/guruai.db`) |
| **PDF Parsing** | pdfplumber + pypdf + PyPDF2 (fallback chain) |
| **Charts** | Plotly + Altair |
| **Styling** | Custom CSS (anime / Ghibli theme) |
| **Fonts** | Zen Maru Gothic + Nunito (Google Fonts) |
| **Language** | Python 3.10+ |

---


## 🙏 Acknowledgements

- [Ollama](https://ollama.com) — for making local LLM inference effortless
- [Meta AI](https://ai.meta.com) — for the llama3 model
- [Streamlit](https://streamlit.io) — for the rapid UI framework
- [pdfplumber](https://github.com/jsvine/pdfplumber) — for reliable PDF text extraction
- [Plotly](https://plotly.com) — for beautiful interactive charts
- Studio Ghibli — for the aesthetic inspiration 🍃

---

<div align="center">

🌸 &nbsp; Made with ❤️ for learners everywhere &nbsp; 🌸

**Powered by llama3 (Ollama) &nbsp;|&nbsp; Built with Streamlit &nbsp;|&nbsp; Runs 100% locally**

If GuruAI helped you learn something new, please consider giving it a ⭐ on GitHub!

</div>