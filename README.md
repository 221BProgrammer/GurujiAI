# 🎓 GuruAI — Your Personalised AI Tutor

> A fully local, private AI-powered tutoring platform built with **Streamlit** and **Ollama (llama3)**. No internet required. No API costs. Everything runs on your own laptop.

![Python](https://img.shields.io/badge/Python-3.10%2B-blue?style=flat-square&logo=python)
![Streamlit](https://img.shields.io/badge/Streamlit-1.35%2B-red?style=flat-square&logo=streamlit)
![Ollama](https://img.shields.io/badge/Ollama-llama3-black?style=flat-square)

---

## ✨ Features

| Feature | Description |
|---|---|
| 📚 **Course Selection** | Choose from School, Competitive Exams, Programming, Professional, or Hobby courses |
| 📄 **Syllabus Loader** | Upload a PDF/image syllabus or let the AI generate one from scratch |
| 🎯 **Pre-Assessment** | Diagnostic quiz that detects your current level (Beginner → Expert) |
| 🗺️ **Learning Path** | Personalised roadmap generated from your syllabus and level |
| 💬 **AI Tutor Chat** | Multi-turn streaming chat with llama3 — explanations, examples, code |
| 📝 **Practice Quiz** | AI-generated MCQ, True/False, Fill-in-the-blank, Short Answer, Code Debug |
| 🙋 **Doubt Resolver** | Focused Q&A with follow-up threads and bookmarking |
| 📊 **Progress Tracker** | Mastery scores, charts, adaptive feedback, and export |
| 👨‍👩‍👧 **Teacher Report** | Printable progress report for parents or teachers |
| 🔒 **100% Private** | Runs entirely on your machine — no data ever leaves your laptop |

---

## 🏗️ Project Structure

```
guruai/
├── app.py                        # Main Streamlit entry point
├── config.py                     # All constants and session keys
├── requirements.txt              # Python dependencies
│
├── assets/
│   └── style.css                 # Anime-style calm natural theme
│
├── pages/                        # Streamlit multi-page navigation
│   ├── 1_course_selection.py
│   ├── 2_syllabus_loader.py
│   ├── 3_assessment.py
│   ├── 4_learning_path.py
│   ├── 5_interactive_learning.py
│   ├── 6_progress_tracker.py
│   ├── 7_doubt_resolver.py
│   └── 8_dashboard.py
│
├── core/                         # AI engine
│   ├── llm_client.py             # Ollama API wrapper (chat, stream, JSON)
│   ├── tutor_agent.py            # Explanations, analogies, code teaching
│   ├── question_generator.py     # All question types + auto-grader
│   ├── syllabus_parser.py        # PDF / image / text / URL parsing
│   ├── adaptive_engine.py        # Mastery scoring, difficulty adaptation
│   ├── assessment_agent.py       # Diagnostic quiz generation & evaluation
│   └── path_generator.py        # Learning path generation & management
│
├── utils/                        # Helpers
│   ├── session_manager.py        # Centralised st.session_state management
│   ├── db_manager.py             # SQLite persistence layer
│   ├── ui_components.py          # Reusable Streamlit UI components
│   ├── prompt_templates.py       # All LLM prompts as reusable functions
│   └── file_handler.py           # File upload, reading, export utilities
│
└── data/                         # Auto-created at runtime (gitignored)
    ├── guruai.db                 # SQLite database
    └── uploads/                  # Temporary uploaded files
```

---

## 🚀 Getting Started

### Prerequisites

- **Python 3.10+**
- **Ollama** installed on your laptop → [ollama.com](https://ollama.com)
- **llama3** model pulled

### 1. Clone the repository

```bash
git clone https://github.com/YOUR_USERNAME/guruai.git
cd guruai
```

### 2. Create a virtual environment

```bash
python -m venv .venv

# Windows
.venv\Scripts\activate

# macOS / Linux
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Pull the llama3 model

```bash
ollama pull llama3
```

### 5. Start Ollama

```bash
ollama serve
```

> Keep this terminal open. Ollama must be running while you use GuruAI.

### 6. Run GuruAI

```bash
streamlit run app.py
```

Open your browser at **http://localhost:8501** 🎉

---

## 🎨 Theme & Design

GuruAI uses an **anime-style calm natural study theme** inspired by Studio Ghibli aesthetics:

- **Warm parchment** background with subtle gradients
- **Zen Maru Gothic** display font (rounded, friendly)
- **Nunito** body font (clean, warm)
- Soft lavender, sage green, and cherry blossom accent colours
- Smooth hover animations and parallax background image support

To change the background image, edit `assets/style.css`:

```css
:root {
    --bg-image-url: url("YOUR_IMAGE_LINK_HERE");
}
```

---

## 🧠 How It Works

```
Student's Level  →  AI Assessment  →  Personalised Learning Path
      ↓
Question  →  AI Explains  →  Generates Practice Problems
      ↓
Progress Tracking  →  Adaptive Difficulty  →  Mastery Achieved
```

All AI processing is handled by **llama3 running locally via Ollama**. The app communicates with Ollama's REST API at `http://localhost:11434`.

---

## 📦 Tech Stack

| Layer | Technology |
|---|---|
| **Frontend** | Streamlit 1.35+ |
| **AI Model** | llama3 via Ollama |
| **Database** | SQLite (via `data/guruai.db`) |
| **PDF Parsing** | pdfplumber + pypdf |
| **Charts** | Plotly + Altair |
| **Styling** | Custom CSS (anime theme) |
| **Language** | Python 3.10+ |

---

## 🤝 Contributing

Pull requests are welcome! For major changes, please open an issue first.

1. Fork the repo
2. Create your branch: `git checkout -b feature/your-feature`
3. Commit your changes: `git commit -m "Add your feature"`
4. Push to the branch: `git push origin feature/your-feature`
5. Open a Pull Request

---


## 🌸 Acknowledgements

- [Ollama](https://ollama.com) for making local LLMs effortless
- [Streamlit](https://streamlit.io) for the rapid UI framework
- [Meta AI](https://ai.meta.com) for the llama3 model
- Studio Ghibli for the aesthetic inspiration 🍃

---

<div align="center">
  Made with 🌸 and ☕ &nbsp;|&nbsp; Powered by llama3 (Ollama) &nbsp;|&nbsp; Built with Streamlit
</div>