"""
GuruAI - Global Configuration
No API keys needed — everything runs locally via Ollama.
"""

OLLAMA_BASE_URL = "http://localhost:11434"
MODEL_NAME      = "llama3"

APP_NAME    = "GuruAI"
APP_TAGLINE = "Your Personalized AI Tutor"
APP_ICON    = "🎓"

COURSES = {
    "🏫 School Education": [
        "Class 1–5 (Primary)",
        "Class 6–8 (Middle)",
        "Class 9–10 (Secondary)",
        "Class 11–12 (Senior Secondary)",
    ],
    "🏆 Competitive Exams": [
        "JEE Mains & Advanced",
        "NEET",
        "UPSC Civil Services",
        "GMAT",
        "GRE",
        "CAT",
    ],
    "💻 Programming": [
        "Python",
        "Java",
        "C++",
        "Web Development (HTML/CSS/JS)",
        "Data Science & ML",
        "DSA & System Design",
    ],
    "🎓 Professional": [
        "MBA Concepts",
        "Law Basics",
        "Medical Sciences",
        "Core Engineering",
    ],
    "🎨 Hobby & Skills": [
        "Music Theory",
        "Digital Art",
        "Language Learning",
        "Photography",
    ],
}

DIFFICULTY_LEVELS = ["Beginner", "Elementary", "Intermediate", "Advanced", "Expert"]

MASTERY_THRESHOLD   = 80   # % score to mark a topic as mastered
PASS_THRESHOLD      = 60   # % score to move to next topic
FAIL_THRESHOLD      = 40   # % score to revise current topic

DEFAULT_QUESTIONS_PER_QUIZ   = 5
MAX_QUESTIONS_PER_QUIZ       = 10
QUESTION_TYPES               = ["MCQ", "True/False", "Short Answer", "Fill in the Blank"]

# Centralizing key names avoids typo bugs across pages
SK_COURSE           = "selected_course"
SK_TOPIC            = "selected_topic"
SK_SYLLABUS         = "parsed_syllabus"
SK_LEVEL            = "student_level"
SK_LEARNING_PATH    = "learning_path"
SK_CHAT_HISTORY     = "chat_history"
SK_PROGRESS         = "progress_data"
SK_CURRENT_QUIZ     = "current_quiz"
SK_QUIZ_ANSWERS     = "quiz_answers"
SK_DIFFICULTY       = "current_difficulty"