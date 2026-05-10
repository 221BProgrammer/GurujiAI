"""
GuruAI - utils/db_manager.py
SQLite-based persistent storage for all student data.
Provides:
  • Database initialisation & schema creation
  • Student profile CRUD
  • Course & syllabus storage
  • Learning path persistence
  • Progress & mastery tracking
  • Quiz attempt history
  • Doubt history storage
  • Study session logging
  • Analytics queries
  • Import / export (JSON backup & restore)
  • Database health checks & maintenance

Database file: data/guruai.db (auto-created on first run)
All functions are safe to call even if the DB does not yet exist.
"""

import sqlite3
import json
import os
import datetime
import contextlib
from typing import Any

DB_DIR  = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")
DB_PATH = os.path.join(DB_DIR, "guruai.db")

SCHEMA_VERSION = 2



def _ensure_data_dir() -> None:
    """Create the data/ directory if it doesn't exist."""
    os.makedirs(DB_DIR, exist_ok=True)


@contextlib.contextmanager
def _get_conn():
    """
    Context manager that yields a SQLite connection with:
    - WAL mode for better concurrency
    - Row factory for dict-like row access
    - Foreign key enforcement
    - Auto-commit on success, rollback on error
    """
    _ensure_data_dir()
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _row_to_dict(row: sqlite3.Row | None) -> dict | None:
    """Convert a sqlite3.Row to a plain dict, or None."""
    return dict(row) if row else None


def _rows_to_dicts(rows: list[sqlite3.Row]) -> list[dict]:
    """Convert a list of sqlite3.Row objects to plain dicts."""
    return [dict(r) for r in rows]


def _now() -> str:
    """Return current UTC timestamp as ISO string."""
    return datetime.datetime.utcnow().isoformat()



def init_db() -> None:
    """
    Initialise the database: create tables if they don't exist,
    and run any pending migrations.
    Safe to call multiple times (idempotent).
    """
    _ensure_data_dir()
    with _get_conn() as conn:
        _create_tables(conn)
        _run_migrations(conn)


def _create_tables(conn: sqlite3.Connection) -> None:
    """Create all tables if they don't exist."""

    conn.execute("""
        CREATE TABLE IF NOT EXISTS meta (
            key   TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS students (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            name       TEXT    NOT NULL DEFAULT 'Student',
            grade      TEXT    DEFAULT '',
            created_at TEXT    NOT NULL,
            updated_at TEXT    NOT NULL
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS courses (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id  INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
            name        TEXT    NOT NULL,
            category    TEXT    DEFAULT '',
            level       TEXT    DEFAULT 'Beginner',
            difficulty  TEXT    DEFAULT 'Beginner',
            is_active   INTEGER DEFAULT 1,
            started_at  TEXT    NOT NULL,
            updated_at  TEXT    NOT NULL
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS syllabi (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            course_id   INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
            source_type TEXT    DEFAULT 'builtin',
            data        TEXT    NOT NULL,  -- JSON list of {unit, topics}
            created_at  TEXT    NOT NULL
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS learning_path (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            course_id   INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
            topic       TEXT    NOT NULL,
            unit        TEXT    NOT NULL,
            position    INTEGER NOT NULL DEFAULT 0,
            mastery     INTEGER NOT NULL DEFAULT 0,
            status      TEXT    NOT NULL DEFAULT 'not_started',
            updated_at  TEXT    NOT NULL,
            UNIQUE(course_id, topic)
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS quiz_attempts (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            course_id    INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
            topic        TEXT    NOT NULL,
            score        INTEGER NOT NULL,
            difficulty   TEXT    DEFAULT 'intermediate',
            question_count INTEGER DEFAULT 0,
            attempted_at TEXT    NOT NULL
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS doubts (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            course_id    INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
            topic        TEXT    NOT NULL,
            question     TEXT    NOT NULL,
            answer       TEXT    NOT NULL,
            style        TEXT    DEFAULT 'standard',
            bookmarked   INTEGER DEFAULT 0,
            followups    TEXT    DEFAULT '[]',  -- JSON list
            created_at   TEXT    NOT NULL
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS study_sessions (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            course_id    INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
            started_at   TEXT    NOT NULL,
            ended_at     TEXT,
            duration_mins INTEGER DEFAULT 0,
            topics_studied TEXT  DEFAULT '[]',  -- JSON list of topic names
            quiz_attempts  INTEGER DEFAULT 0,
            doubts_resolved INTEGER DEFAULT 0
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS chat_messages (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            course_id  INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
            topic      TEXT    NOT NULL,
            role       TEXT    NOT NULL,   -- 'user' | 'assistant'
            content    TEXT    NOT NULL,
            created_at TEXT    NOT NULL
        )
    """)

    conn.execute("CREATE INDEX IF NOT EXISTS idx_lp_course   ON learning_path(course_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_qa_course   ON quiz_attempts(course_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_qa_topic    ON quiz_attempts(topic)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_doubts_course ON doubts(course_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_chat_course ON chat_messages(course_id, topic)")

    # Store schema version
    conn.execute(
        "INSERT OR IGNORE INTO meta (key, value) VALUES (?, ?)",
        ("schema_version", str(SCHEMA_VERSION)),
    )


def _run_migrations(conn: sqlite3.Connection) -> None:
    """Apply any pending schema migrations."""
    row = conn.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone()
    current = int(row["value"]) if row else 1

    if current < 2:
        try:
            conn.execute("ALTER TABLE doubts ADD COLUMN followups TEXT DEFAULT '[]'")
        except sqlite3.OperationalError:
            pass   # column already exists
        conn.execute(
            "INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)",
            ("schema_version", "2"),
        )



def create_student(name: str = "Student", grade: str = "") -> int:
    """
    Create a new student profile.

    Returns:
        New student ID.
    """
    now = _now()
    with _get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO students (name, grade, created_at, updated_at) VALUES (?,?,?,?)",
            (name, grade, now, now),
        )
        return cur.lastrowid


def get_student(student_id: int) -> dict | None:
    """Fetch a student profile by ID."""
    with _get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM students WHERE id=?", (student_id,)
        ).fetchone()
        return _row_to_dict(row)


def get_or_create_default_student() -> int:
    """
    Return the ID of the first student, or create one if none exists.
    Used in single-user mode (typical for local Ollama deployments).

    Returns:
        Student ID (always 1 in single-user mode).
    """
    with _get_conn() as conn:
        row = conn.execute("SELECT id FROM students ORDER BY id LIMIT 1").fetchone()
        if row:
            return row["id"]
    return create_student()


def update_student(student_id: int, name: str = None, grade: str = None) -> bool:
    """Update student name or grade. Only provided fields are updated."""
    fields, values = [], []
    if name is not None:
        fields.append("name=?");  values.append(name)
    if grade is not None:
        fields.append("grade=?"); values.append(grade)
    if not fields:
        return False
    fields.append("updated_at=?"); values.append(_now())
    values.append(student_id)
    with _get_conn() as conn:
        conn.execute(
            f"UPDATE students SET {', '.join(fields)} WHERE id=?", values
        )
    return True



def create_course(
    student_id: int,
    name: str,
    category: str = "",
    level: str = "Beginner",
) -> int:
    """
    Create a new course record for a student.

    Returns:
        New course ID.
    """
    now = _now()
    with _get_conn() as conn:
        # Deactivate all other courses for this student
        conn.execute(
            "UPDATE courses SET is_active=0 WHERE student_id=?", (student_id,)
        )
        cur = conn.execute(
            """INSERT INTO courses
               (student_id, name, category, level, difficulty, is_active, started_at, updated_at)
               VALUES (?,?,?,?,?,1,?,?)""",
            (student_id, name, category, level, level, now, now),
        )
        return cur.lastrowid


def get_course(course_id: int) -> dict | None:
    """Fetch a course record by ID."""
    with _get_conn() as conn:
        row = conn.execute("SELECT * FROM courses WHERE id=?", (course_id,)).fetchone()
        return _row_to_dict(row)


def get_active_course(student_id: int) -> dict | None:
    """Return the currently active course for a student."""
    with _get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM courses WHERE student_id=? AND is_active=1 ORDER BY updated_at DESC LIMIT 1",
            (student_id,),
        ).fetchone()
        return _row_to_dict(row)


def get_all_courses(student_id: int) -> list[dict]:
    """Return all courses for a student, most recent first."""
    with _get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM courses WHERE student_id=? ORDER BY updated_at DESC",
            (student_id,),
        ).fetchall()
        return _rows_to_dicts(rows)


def update_course_level(course_id: int, level: str, difficulty: str) -> None:
    """Update the level and difficulty for a course."""
    with _get_conn() as conn:
        conn.execute(
            "UPDATE courses SET level=?, difficulty=?, updated_at=? WHERE id=?",
            (level, difficulty, _now(), course_id),
        )


def get_or_create_course(student_id: int, name: str, category: str = "") -> int:
    """
    Return the course_id for an existing active course, or create one.
    Convenience wrapper used when syncing from session state.
    """
    active = get_active_course(student_id)
    if active and active["name"] == name:
        return active["id"]
    return create_course(student_id, name, category)



def save_syllabus(
    course_id: int,
    syllabus: list[dict],
    source_type: str = "builtin",
) -> int:
    """
    Persist a parsed syllabus for a course.

    Args:
        course_id   : Course to attach the syllabus to.
        syllabus    : List of {unit, topics} dicts.
        source_type : "builtin" | "pdf" | "image" | "url" | "ai_generated"

    Returns:
        New syllabus record ID.
    """
    with _get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO syllabi (course_id, source_type, data, created_at) VALUES (?,?,?,?)",
            (course_id, source_type, json.dumps(syllabus), _now()),
        )
        return cur.lastrowid


def get_syllabus(course_id: int) -> list[dict] | None:
    """Return the most recent syllabus for a course."""
    with _get_conn() as conn:
        row = conn.execute(
            "SELECT data FROM syllabi WHERE course_id=? ORDER BY created_at DESC LIMIT 1",
            (course_id,),
        ).fetchone()
        if row:
            return json.loads(row["data"])
        return None



def save_learning_path(course_id: int, path: list[dict]) -> None:
    """
    Persist the full learning path for a course.
    Replaces the existing path for this course.

    Args:
        course_id : Course ID.
        path      : Flat list of {unit, topic, mastery, status} dicts.
    """
    now = _now()
    with _get_conn() as conn:
        conn.execute("DELETE FROM learning_path WHERE course_id=?", (course_id,))
        conn.executemany(
            """INSERT INTO learning_path
               (course_id, topic, unit, position, mastery, status, updated_at)
               VALUES (?,?,?,?,?,?,?)""",
            [
                (course_id, t["topic"], t.get("unit", ""), i,
                 t.get("mastery", 0), t.get("status", "not_started"), now)
                for i, t in enumerate(path)
            ],
        )


def load_learning_path(course_id: int) -> list[dict]:
    """
    Load the learning path for a course from the database.

    Returns:
        Ordered list of {unit, topic, mastery, status} dicts.
    """
    with _get_conn() as conn:
        rows = conn.execute(
            """SELECT unit, topic, mastery, status
               FROM learning_path
               WHERE course_id=?
               ORDER BY position""",
            (course_id,),
        ).fetchall()
        return _rows_to_dicts(rows)


def update_topic_mastery(
    course_id: int,
    topic: str,
    mastery: int,
    status: str | None = None,
) -> None:
    """
    Update mastery and status for a single topic in the learning path.

    Args:
        course_id : Course ID.
        topic     : Topic name.
        mastery   : New mastery % (0–100).
        status    : Optional status override. Auto-derived if None.
    """
    if status is None:
        status = (
            "mastered"    if mastery >= 80 else
            "in_progress" if mastery > 0  else
            "not_started"
        )
    with _get_conn() as conn:
        conn.execute(
            """UPDATE learning_path
               SET mastery=?, status=?, updated_at=?
               WHERE course_id=? AND topic=?""",
            (mastery, status, _now(), course_id, topic),
        )



def record_quiz_attempt(
    course_id: int,
    topic: str,
    score: int,
    difficulty: str = "intermediate",
    question_count: int = 0,
) -> int:
    """
    Record a single quiz attempt for a topic.

    Returns:
        New attempt record ID.
    """
    with _get_conn() as conn:
        cur = conn.execute(
            """INSERT INTO quiz_attempts
               (course_id, topic, score, difficulty, question_count, attempted_at)
               VALUES (?,?,?,?,?,?)""",
            (course_id, topic, score, difficulty, question_count, _now()),
        )
        return cur.lastrowid


def get_quiz_attempts(
    course_id: int,
    topic: str | None = None,
) -> list[dict]:
    """
    Retrieve quiz attempts for a course, optionally filtered by topic.

    Returns:
        List of attempt dicts ordered by most recent first.
    """
    with _get_conn() as conn:
        if topic:
            rows = conn.execute(
                """SELECT * FROM quiz_attempts
                   WHERE course_id=? AND topic=?
                   ORDER BY attempted_at DESC""",
                (course_id, topic),
            ).fetchall()
        else:
            rows = conn.execute(
                """SELECT * FROM quiz_attempts
                   WHERE course_id=?
                   ORDER BY attempted_at DESC""",
                (course_id,),
            ).fetchall()
        return _rows_to_dicts(rows)


def get_topic_attempt_scores(course_id: int, topic: str) -> list[int]:
    """Return just the score values for a topic, oldest first."""
    with _get_conn() as conn:
        rows = conn.execute(
            """SELECT score FROM quiz_attempts
               WHERE course_id=? AND topic=?
               ORDER BY attempted_at ASC""",
            (course_id, topic),
        ).fetchall()
        return [r["score"] for r in rows]


def get_attempt_stats(course_id: int) -> dict:
    """
    Return aggregated attempt statistics for a course.

    Returns:
        {
            "total_attempts": int,
            "topics_attempted": int,
            "avg_score": float,
            "best_score": int,
            "worst_score": int,
        }
    """
    with _get_conn() as conn:
        row = conn.execute(
            """SELECT
                COUNT(*)           AS total_attempts,
                COUNT(DISTINCT topic) AS topics_attempted,
                AVG(score)         AS avg_score,
                MAX(score)         AS best_score,
                MIN(score)         AS worst_score
               FROM quiz_attempts
               WHERE course_id=?""",
            (course_id,),
        ).fetchone()
        if row:
            return {
                "total_attempts":   row["total_attempts"] or 0,
                "topics_attempted": row["topics_attempted"] or 0,
                "avg_score":        round(row["avg_score"] or 0, 1),
                "best_score":       row["best_score"] or 0,
                "worst_score":      row["worst_score"] or 0,
            }
        return {
            "total_attempts": 0, "topics_attempted": 0,
            "avg_score": 0.0,   "best_score": 0, "worst_score": 0,
        }



def save_doubt(
    course_id: int,
    topic: str,
    question: str,
    answer: str,
    style: str = "standard",
    followups: list | None = None,
) -> int:
    """
    Persist a resolved doubt.

    Returns:
        New doubt record ID.
    """
    with _get_conn() as conn:
        cur = conn.execute(
            """INSERT INTO doubts
               (course_id, topic, question, answer, style, bookmarked, followups, created_at)
               VALUES (?,?,?,?,?,0,?,?)""",
            (
                course_id, topic, question, answer, style,
                json.dumps(followups or []),
                _now(),
            ),
        )
        return cur.lastrowid


def get_doubts(
    course_id: int,
    topic: str | None = None,
    bookmarked_only: bool = False,
) -> list[dict]:
    """
    Retrieve doubts for a course.

    Args:
        topic           : Filter by topic (optional).
        bookmarked_only : If True, return only bookmarked doubts.

    Returns:
        List of doubt dicts, newest first.
    """
    where_parts = ["course_id=?"]
    values: list[Any] = [course_id]

    if topic:
        where_parts.append("topic=?")
        values.append(topic)
    if bookmarked_only:
        where_parts.append("bookmarked=1")

    where = " AND ".join(where_parts)

    with _get_conn() as conn:
        rows = conn.execute(
            f"SELECT * FROM doubts WHERE {where} ORDER BY created_at DESC",
            values,
        ).fetchall()

    doubts = []
    for row in rows:
        d = dict(row)
        try:
            d["followups"] = json.loads(d.get("followups", "[]"))
        except (json.JSONDecodeError, TypeError):
            d["followups"] = []
        d["bookmarked"] = bool(d.get("bookmarked", 0))
        doubts.append(d)
    return doubts


def toggle_doubt_bookmark(doubt_id: int) -> bool:
    """Toggle the bookmarked status of a doubt. Returns new bookmarked state."""
    with _get_conn() as conn:
        row = conn.execute(
            "SELECT bookmarked FROM doubts WHERE id=?", (doubt_id,)
        ).fetchone()
        if not row:
            return False
        new_state = 0 if row["bookmarked"] else 1
        conn.execute(
            "UPDATE doubts SET bookmarked=? WHERE id=?", (new_state, doubt_id)
        )
        return bool(new_state)


def update_doubt_followups(doubt_id: int, followups: list) -> None:
    """Append follow-up messages to a doubt record."""
    with _get_conn() as conn:
        conn.execute(
            "UPDATE doubts SET followups=? WHERE id=?",
            (json.dumps(followups), doubt_id),
        )


def delete_doubt(doubt_id: int) -> None:
    """Delete a single doubt record."""
    with _get_conn() as conn:
        conn.execute("DELETE FROM doubts WHERE id=?", (doubt_id,))



def start_session(course_id: int) -> int:
    """
    Record the start of a new study session.

    Returns:
        New session ID.
    """
    with _get_conn() as conn:
        cur = conn.execute(
            """INSERT INTO study_sessions
               (course_id, started_at, ended_at, duration_mins,
                topics_studied, quiz_attempts, doubts_resolved)
               VALUES (?,?,NULL,0,'[]',0,0)""",
            (course_id, _now()),
        )
        return cur.lastrowid


def end_session(
    session_id: int,
    duration_mins: int,
    topics_studied: list[str],
    quiz_attempts: int,
    doubts_resolved: int,
) -> None:
    """Update a study session with end-of-session stats."""
    with _get_conn() as conn:
        conn.execute(
            """UPDATE study_sessions
               SET ended_at=?, duration_mins=?, topics_studied=?,
                   quiz_attempts=?, doubts_resolved=?
               WHERE id=?""",
            (
                _now(), duration_mins,
                json.dumps(topics_studied),
                quiz_attempts, doubts_resolved,
                session_id,
            ),
        )


def get_sessions(course_id: int, limit: int = 10) -> list[dict]:
    """Return recent study sessions for a course."""
    with _get_conn() as conn:
        rows = conn.execute(
            """SELECT * FROM study_sessions
               WHERE course_id=?
               ORDER BY started_at DESC
               LIMIT ?""",
            (course_id, limit),
        ).fetchall()

    sessions = []
    for row in rows:
        s = dict(row)
        try:
            s["topics_studied"] = json.loads(s.get("topics_studied", "[]"))
        except (json.JSONDecodeError, TypeError):
            s["topics_studied"] = []
        sessions.append(s)
    return sessions


def get_streak(course_id: int) -> int:
    """
    Compute the current study streak in days.
    A streak is the number of consecutive days with at least one session.

    Returns:
        Streak count (int).
    """
    with _get_conn() as conn:
        rows = conn.execute(
            """SELECT DISTINCT date(started_at) AS day
               FROM study_sessions
               WHERE course_id=?
               ORDER BY day DESC""",
            (course_id,),
        ).fetchall()

    if not rows:
        return 0

    days   = [r["day"] for r in rows]
    streak = 1
    today  = datetime.date.today()

    # Check if there was activity today or yesterday (grace period)
    latest = datetime.date.fromisoformat(days[0])
    if (today - latest).days > 1:
        return 0   # streak broken

    for i in range(1, len(days)):
        prev = datetime.date.fromisoformat(days[i - 1])
        curr = datetime.date.fromisoformat(days[i])
        if (prev - curr).days == 1:
            streak += 1
        else:
            break

    return streak



def save_chat_message(
    course_id: int,
    topic: str,
    role: str,
    content: str,
) -> int:
    """
    Persist a single chat message.

    Returns:
        New message ID.
    """
    with _get_conn() as conn:
        cur = conn.execute(
            """INSERT INTO chat_messages
               (course_id, topic, role, content, created_at)
               VALUES (?,?,?,?,?)""",
            (course_id, topic, role, content, _now()),
        )
        return cur.lastrowid


def get_chat_history(
    course_id: int,
    topic: str,
    limit: int = 50,
) -> list[dict]:
    """
    Load chat history for a topic (most recent `limit` messages).

    Returns:
        List of {role, content} dicts, oldest first.
    """
    with _get_conn() as conn:
        rows = conn.execute(
            """SELECT role, content FROM chat_messages
               WHERE course_id=? AND topic=?
               ORDER BY created_at ASC
               LIMIT ?""",
            (course_id, topic, limit),
        ).fetchall()
        return _rows_to_dicts(rows)


def clear_chat_history(course_id: int, topic: str) -> None:
    """Delete all chat messages for a topic."""
    with _get_conn() as conn:
        conn.execute(
            "DELETE FROM chat_messages WHERE course_id=? AND topic=?",
            (course_id, topic),
        )



def get_progress_summary(course_id: int) -> dict:
    """
    Return a high-level progress summary for a course.

    Returns:
        {
            "total_topics"    : int,
            "mastered"        : int,
            "in_progress"     : int,
            "not_started"     : int,
            "avg_mastery"     : float,
            "completion_pct"  : int,
            "total_attempts"  : int,
            "total_doubts"    : int,
            "study_days"      : int,
        }
    """
    with _get_conn() as conn:
        lp_row = conn.execute(
            """SELECT
                COUNT(*)                             AS total,
                SUM(CASE WHEN status='mastered'    THEN 1 ELSE 0 END) AS mastered,
                SUM(CASE WHEN status='in_progress' THEN 1 ELSE 0 END) AS in_progress,
                SUM(CASE WHEN status='not_started' THEN 1 ELSE 0 END) AS not_started,
                AVG(mastery)                         AS avg_mastery
               FROM learning_path WHERE course_id=?""",
            (course_id,),
        ).fetchone()

        attempts_row = conn.execute(
            "SELECT COUNT(*) AS cnt FROM quiz_attempts WHERE course_id=?",
            (course_id,),
        ).fetchone()

        doubts_row = conn.execute(
            "SELECT COUNT(*) AS cnt FROM doubts WHERE course_id=?",
            (course_id,),
        ).fetchone()

        days_row = conn.execute(
            """SELECT COUNT(DISTINCT date(started_at)) AS days
               FROM study_sessions WHERE course_id=?""",
            (course_id,),
        ).fetchone()

    total    = lp_row["total"]     if lp_row else 0
    mastered = lp_row["mastered"]  if lp_row else 0
    avg_m    = lp_row["avg_mastery"] if lp_row else 0

    return {
        "total_topics":   total or 0,
        "mastered":       mastered or 0,
        "in_progress":    lp_row["in_progress"]  if lp_row else 0,
        "not_started":    lp_row["not_started"]  if lp_row else 0,
        "avg_mastery":    round(avg_m or 0, 1),
        "completion_pct": int((mastered / total) * 100) if total else 0,
        "total_attempts": attempts_row["cnt"] if attempts_row else 0,
        "total_doubts":   doubts_row["cnt"]   if doubts_row   else 0,
        "study_days":     days_row["days"]    if days_row     else 0,
    }


def get_weak_topics(course_id: int, limit: int = 5) -> list[dict]:
    """
    Return topics with the most attempts but lowest mastery.
    These are the student's weak spots.
    """
    with _get_conn() as conn:
        rows = conn.execute(
            """SELECT lp.topic, lp.unit, lp.mastery,
                      COUNT(qa.id) AS attempts,
                      AVG(qa.score) AS avg_score
               FROM learning_path lp
               LEFT JOIN quiz_attempts qa ON qa.course_id=lp.course_id AND qa.topic=lp.topic
               WHERE lp.course_id=? AND lp.mastery < 60
               GROUP BY lp.topic
               ORDER BY attempts DESC, lp.mastery ASC
               LIMIT ?""",
            (course_id, limit),
        ).fetchall()
        return _rows_to_dicts(rows)


def get_unit_progress(course_id: int) -> list[dict]:
    """
    Return average mastery per unit for a course.

    Returns:
        List of {unit, avg_mastery, mastered, total, completion_pct} dicts.
    """
    with _get_conn() as conn:
        rows = conn.execute(
            """SELECT
                unit,
                AVG(mastery)  AS avg_mastery,
                SUM(CASE WHEN status='mastered' THEN 1 ELSE 0 END) AS mastered,
                COUNT(*)      AS total
               FROM learning_path
               WHERE course_id=?
               GROUP BY unit
               ORDER BY MIN(position)""",
            (course_id,),
        ).fetchall()

    results = []
    for row in rows:
        d               = dict(row)
        d["avg_mastery"] = round(d["avg_mastery"] or 0, 1)
        d["completion_pct"] = int((d["mastered"] / d["total"]) * 100) if d["total"] else 0
        results.append(d)
    return results



def sync_path_to_db(course_id: int, path: list[dict]) -> None:
    """
    Sync the in-memory learning path to the database.
    Updates mastery and status for each topic without replacing the path order.
    """
    now = _now()
    with _get_conn() as conn:
        for t in path:
            conn.execute(
                """INSERT INTO learning_path (course_id, topic, unit, position, mastery, status, updated_at)
                   VALUES (?,?,?,?,?,?,?)
                   ON CONFLICT(course_id, topic) DO UPDATE SET
                       mastery=excluded.mastery,
                       status=excluded.status,
                       updated_at=excluded.updated_at""",
                (
                    course_id, t["topic"], t.get("unit", ""),
                    0,  # position preserved by ON CONFLICT
                    t.get("mastery", 0),
                    t.get("status", "not_started"),
                    now,
                ),
            )


def sync_progress_to_db(course_id: int, progress: dict) -> None:
    """
    Sync the in-memory progress dict (quiz attempts) to the database.
    Only inserts NEW attempts that aren't already in the DB.
    """
    for topic, data in progress.items():
        existing_count = len(get_topic_attempt_scores(course_id, topic))
        all_attempts   = data.get("attempts", [])
        new_attempts   = all_attempts[existing_count:]
        for score in new_attempts:
            record_quiz_attempt(course_id, topic, score)



def export_course_data(course_id: int) -> dict:
    """
    Export all data for a course as a JSON-serialisable dict.
    Suitable for backup or cross-device transfer.

    Returns:
        Full course data dict.
    """
    course    = get_course(course_id) or {}
    syllabus  = get_syllabus(course_id) or []
    path      = load_learning_path(course_id)
    attempts  = get_quiz_attempts(course_id)
    doubts    = get_doubts(course_id)
    sessions  = get_sessions(course_id, limit=100)
    summary   = get_progress_summary(course_id)

    return {
        "exported_at": _now(),
        "schema_version": SCHEMA_VERSION,
        "course":    course,
        "syllabus":  syllabus,
        "path":      path,
        "attempts":  attempts,
        "doubts":    doubts,
        "sessions":  sessions,
        "summary":   summary,
    }


def import_course_data(student_id: int, data: dict) -> int:
    """
    Import previously exported course data.
    Creates a new course record and restores all associated data.

    Args:
        student_id : Student to assign the course to.
        data       : Dict from export_course_data().

    Returns:
        New course ID.
    """
    course_info = data.get("course", {})
    name        = course_info.get("name", "Imported Course")
    category    = course_info.get("category", "")
    level       = course_info.get("level", "Beginner")

    # Create course
    course_id = create_course(student_id, name, category, level)

    # Restore syllabus
    syllabus = data.get("syllabus", [])
    if syllabus:
        save_syllabus(course_id, syllabus, source_type="imported")

    # Restore learning path
    path = data.get("path", [])
    if path:
        save_learning_path(course_id, path)

    # Restore quiz attempts
    for attempt in data.get("attempts", []):
        record_quiz_attempt(
            course_id,
            topic          = attempt.get("topic", ""),
            score          = attempt.get("score", 0),
            difficulty     = attempt.get("difficulty", "intermediate"),
            question_count = attempt.get("question_count", 0),
        )

    # Restore doubts
    for doubt in data.get("doubts", []):
        save_doubt(
            course_id,
            topic     = doubt.get("topic", ""),
            question  = doubt.get("question", ""),
            answer    = doubt.get("answer", ""),
            style     = doubt.get("style", "standard"),
            followups = doubt.get("followups", []),
        )

    return course_id



def get_db_stats() -> dict:
    """
    Return basic database statistics.

    Returns:
        {
            "db_size_kb"    : float,
            "students"      : int,
            "courses"       : int,
            "topics_tracked": int,
            "quiz_attempts" : int,
            "doubts"        : int,
            "chat_messages" : int,
        }
    """
    size_kb = 0.0
    if os.path.exists(DB_PATH):
        size_kb = round(os.path.getsize(DB_PATH) / 1024, 1)

    with _get_conn() as conn:
        def _count(table: str) -> int:
            return conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]

        return {
            "db_size_kb":     size_kb,
            "students":       _count("students"),
            "courses":        _count("courses"),
            "topics_tracked": _count("learning_path"),
            "quiz_attempts":  _count("quiz_attempts"),
            "doubts":         _count("doubts"),
            "chat_messages":  _count("chat_messages"),
        }


def vacuum_db() -> None:
    """Run VACUUM to reclaim unused space. Use after bulk deletes."""
    with _get_conn() as conn:
        conn.execute("VACUUM")


def delete_course_data(course_id: int) -> None:
    """
    Delete all data for a course (cascade deletes handle related records).
    """
    with _get_conn() as conn:
        conn.execute("DELETE FROM courses WHERE id=?", (course_id,))


def db_exists() -> bool:
    """Return True if the database file exists on disk."""
    return os.path.isfile(DB_PATH)