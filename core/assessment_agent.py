"""
GuruAI - core/assessment_agent.py
Handles everything related to student assessment:
  • Pre-assessment quiz generation (diagnostic)
  • Post-topic quiz generation (mastery check)
  • Unit-end assessment generation
  • Answer evaluation (MCQ + open-ended)
  • Level detection from quiz results
  • Skill gap analysis
  • Assessment report generation
  • Adaptive re-assessment (when student requests retake)
"""

import math
from typing import Literal

from core.llm_client import generate_json, generate, chat

AssessmentType  = Literal["diagnostic", "topic", "unit", "final"]
DifficultyLevel = Literal["Beginner", "Elementary", "Intermediate", "Advanced", "Expert"]

DIFFICULTY_LEVELS: list[str] = [
    "Beginner", "Elementary", "Intermediate", "Advanced", "Expert"
]

MASTERY_THRESHOLD = 80   # % — topic mastered
PASS_THRESHOLD    = 60   # % — acceptable
FAIL_THRESHOLD    = 40   # % — needs more work



def _system_prompt() -> str:
    return (
        "You are an expert educational assessment designer. "
        "Respond ONLY with valid JSON — no explanation, "
        "no markdown fences, no preamble, no trailing text."
    )


def _validate_mcq(q: dict) -> bool:
    """Ensure an MCQ question is well-formed."""
    return (
        bool(q.get("question"))
        and isinstance(q.get("options"), list)
        and len(q["options"]) == 4
        and q.get("answer") in q["options"]
        and bool(q.get("explanation"))
    )


def _enrich_question(q: dict, idx: int, difficulty: str, topic: str) -> dict:
    """Add missing metadata fields to a question dict."""
    q.setdefault("id",          idx + 1)
    q.setdefault("type",        "MCQ")
    q.setdefault("difficulty",  difficulty)
    q.setdefault("topic",       topic)
    q.setdefault("options",     [])
    q.setdefault("explanation", "")
    q.setdefault("hints",       [])
    q.setdefault("code",        "")   # optional code snippet
    return q


def _flatten_syllabus(syllabus: list[dict], max_topics: int = 15) -> str:
    """Convert syllabus into a compact bullet list for prompts."""
    lines = []
    count = 0
    for unit in syllabus:
        for topic in unit.get("topics", []):
            lines.append(f"  - [{unit['unit']}] {topic}")
            count += 1
            if count >= max_topics:
                return "\n".join(lines)
    return "\n".join(lines)


def _distribute(total: int, n_levels: int = 3) -> list[int]:
    """
    Distribute `total` questions across n_levels as evenly as possible.
    e.g. distribute(7, 3) → [3, 2, 2]
    """
    base     = total // n_levels
    leftover = total % n_levels
    counts   = [base] * n_levels
    for i in range(leftover):
        counts[i] += 1
    return counts



def generate_diagnostic_quiz(
    course: str,
    syllabus: list[dict],
    n: int = 5,
) -> list[dict]:
    """
    Generate a diagnostic pre-assessment quiz that spans the full syllabus
    from beginner to advanced. Used at Step 3 to detect the student's level.

    Args:
        course   : Course name.
        syllabus : Parsed syllabus (list of {unit, topics}).
        n        : Total number of questions to generate.

    Returns:
        List of validated question dicts, each containing:
        {id, type, difficulty, topic, question, code,
         options, answer, explanation, hints}
    """
    topic_list = _flatten_syllabus(syllabus, max_topics=15)
    b, m, a    = _distribute(n, 3)   # beginner, intermediate, advanced counts

    prompt = f"""
Generate a diagnostic quiz for the course: "{course}".

Topics available in the syllabus:
{topic_list}

Generate exactly {n} multiple-choice questions:
- {b} beginner-level question(s)   — basic recall, definitions
- {m} intermediate-level question(s) — application, understanding
- {a} advanced-level question(s)   — analysis, code output, edge cases

For code-related courses, at least {max(1, n // 3)} questions should
include a short code snippet inside the "question" field using markdown
triple-backtick formatting, like:

"question": "What is the output of the following code?\\n\\n```python\\nprint(2 ** 3)\\n```"

Return a JSON array:
[
  {{
    "id": 1,
    "difficulty": "beginner",
    "topic": "Variables & Data Types",
    "question": "Which of the following is a valid Python variable name?",
    "code": "",
    "options": ["2name", "_my_var", "my-var", "class"],
    "answer": "_my_var",
    "explanation": "Variable names can start with a letter or underscore, not a digit or hyphen. 'class' is a reserved keyword.",
    "hints": ["Think about Python naming rules", "Reserved words cannot be variable names"]
  }},
  {{
    "id": 2,
    "difficulty": "intermediate",
    "topic": "Control Flow: if/elif/else",
    "question": "What will be printed when running the following code?\\n\\n```python\\nx = 10\\nif x > 5:\\n    print('Hello, World!')\\nelif x > 8:\\n    print('Goodbye, World!')\\nelse:\\n    print('Python is awesome!')\\n```",
    "code": "x = 10\\nif x > 5:\\n    print('Hello, World!')\\nelif x > 8:\\n    print('Goodbye, World!')\\nelse:\\n    print('Python is awesome!')",
    "options": ["Hello, World!", "Goodbye, World!", "Python is awesome!", "None"],
    "answer": "Hello, World!",
    "explanation": "Since x=10 > 5, the first condition is True and 'Hello, World!' is printed. Python stops checking further conditions.",
    "hints": ["Python evaluates if/elif/else top to bottom", "It stops at the first True condition"]
  }}
]

Rules:
- Every question must have exactly 4 options.
- "answer" must exactly match one option.
- Distractors must be plausible, not obviously wrong.
- Cover different topics spread across the syllabus.
- For code questions, put the full formatted question (including code block) in "question".
- "code" field holds the raw code only (no markdown), for reference.
- Return exactly {n} questions.
"""
    try:
        result = generate_json(prompt, system_prompt=_system_prompt())
        if isinstance(result, list):
            valid = []
            for i, q in enumerate(result):
                if isinstance(q, dict) and _validate_mcq(q):
                    valid.append(_enrich_question(q, i, q.get("difficulty", "intermediate"), q.get("topic", course)))
            if valid:
                return valid[:n]
    except Exception as e:
        pass
    return []



def generate_topic_quiz(
    topic: str,
    course: str,
    difficulty: DifficultyLevel = "Intermediate",
    n: int = 5,
    include_code: bool = True,
) -> list[dict]:
    """
    Generate a focused quiz for a single topic to check mastery.
    Used after a student finishes studying a topic.

    Args:
        topic        : The specific topic to assess.
        course       : Course context.
        difficulty   : Current student difficulty level.
        n            : Number of questions.
        include_code : Whether to include code-based questions (for programming courses).

    Returns:
        List of validated question dicts.
    """
    code_instruction = (
        f"At least {max(1, n // 3)} questions should include a short code snippet "
        "using markdown triple-backtick formatting inside the 'question' field."
        if include_code else
        "Do not include code snippets — focus on conceptual questions."
    )

    prompt = f"""
Generate {n} multiple-choice questions specifically on: "{topic}"
Course: "{course}"
Difficulty level: {difficulty}

{code_instruction}

Questions should test:
- Definition and core concept of "{topic}"
- How "{topic}" works in practice
- Common mistakes and edge cases
- Comparison with related concepts

Return a JSON array:
[
  {{
    "id": 1,
    "difficulty": "{difficulty.lower()}",
    "topic": "{topic}",
    "question": "Question text here (include ```language\\ncode\\n``` if code-based)",
    "code": "raw code only, no markdown (empty string if no code)",
    "options": ["Option A", "Option B", "Option C", "Option D"],
    "answer": "Option A",
    "explanation": "Clear explanation of why this is correct.",
    "hints": ["Hint 1", "Hint 2"]
  }}
]

Rules:
- Exactly 4 options per question.
- "answer" must exactly match one option.
- All questions must be about "{topic}" specifically.
- Vary question styles: recall, application, output prediction, error spotting.
- Return exactly {n} questions.
"""
    try:
        result = generate_json(prompt, system_prompt=_system_prompt())
        if isinstance(result, list):
            valid = []
            for i, q in enumerate(result):
                if isinstance(q, dict) and _validate_mcq(q):
                    valid.append(_enrich_question(q, i, difficulty.lower(), topic))
            if valid:
                return valid[:n]
    except Exception:
        pass
    return []



def generate_unit_assessment(
    unit_name: str,
    unit_topics: list[str],
    course: str,
    difficulty: DifficultyLevel = "Intermediate",
    n: int = 10,
) -> list[dict]:
    """
    Generate a comprehensive end-of-unit assessment covering all topics in a unit.

    Args:
        unit_name   : Name of the unit.
        unit_topics : List of topic names in the unit.
        course      : Course name.
        difficulty  : Student's current level.
        n           : Total number of questions (distributed across topics).

    Returns:
        List of validated question dicts.
    """
    topics_str  = "\n".join(f"  - {t}" for t in unit_topics)
    n_per_topic = max(1, n // len(unit_topics)) if unit_topics else n

    prompt = f"""
Generate a unit-end assessment for: "{unit_name}" (course: "{course}")
Student difficulty level: {difficulty}

Topics in this unit:
{topics_str}

Generate exactly {n} questions, distributed across all topics above.
Aim for approximately {n_per_topic} question(s) per topic.

Include a mix of:
- Recall questions (basic definitions)
- Application questions (how/when to use)
- Code output questions (what does this print?)
- Error spotting questions (what's wrong with this code?)

For code questions, use markdown triple-backtick formatting inside the "question" field.

Return a JSON array:
[
  {{
    "id": 1,
    "difficulty": "{difficulty.lower()}",
    "topic": "Specific topic from the unit",
    "question": "Question text (with ```language\\ncode\\n``` if applicable)",
    "code": "raw code only (empty string if no code)",
    "options": ["A", "B", "C", "D"],
    "answer": "A",
    "explanation": "Why A is correct.",
    "hints": ["Hint 1"]
  }}
]

Rules:
- Exactly 4 options per question.
- "answer" must match an option exactly.
- Cover every topic in the unit at least once.
- Return exactly {n} questions.
"""
    try:
        result = generate_json(prompt, system_prompt=_system_prompt())
        if isinstance(result, list):
            valid = []
            for i, q in enumerate(result):
                if isinstance(q, dict) and _validate_mcq(q):
                    valid.append(_enrich_question(q, i, difficulty.lower(), q.get("topic", unit_name)))
            if valid:
                return valid[:n]
    except Exception:
        pass
    return []



def evaluate_mcq_answers(
    questions: list[dict],
    student_answers: dict[str, str],
) -> dict:
    """
    Evaluate MCQ answers instantly (exact match).

    Args:
        questions       : List of question dicts.
        student_answers : {str(question_id): selected_option}.

    Returns:
        {
            "total": int,
            "correct": int,
            "score_pct": int,
            "per_question": [result dicts],
            "topic_scores": {topic: score_pct},
        }
    """
    per_question = []
    topic_map: dict[str, list[bool]] = {}

    for q in questions:
        qid         = str(q.get("id", ""))
        ua          = student_answers.get(qid, "")
        correct_ans = q.get("answer", "")
        is_correct  = (ua.strip() == correct_ans.strip())
        topic       = q.get("topic", "General")

        topic_map.setdefault(topic, []).append(is_correct)

        per_question.append({
            "id":             q.get("id"),
            "topic":          topic,
            "question":       q.get("question", ""),
            "code":           q.get("code", ""),
            "user_answer":    ua,
            "correct_answer": correct_ans,
            "is_correct":     is_correct,
            "explanation":    q.get("explanation", ""),
            "options":        q.get("options", []),
            "difficulty":     q.get("difficulty", "intermediate"),
        })

    total    = len(questions)
    correct  = sum(1 for r in per_question if r["is_correct"])
    score_pct = int((correct / total) * 100) if total else 0

    # Per-topic accuracy
    topic_scores = {
        topic: int((sum(results) / len(results)) * 100)
        for topic, results in topic_map.items()
    }

    return {
        "total":         total,
        "correct":       correct,
        "score_pct":     score_pct,
        "per_question":  per_question,
        "topic_scores":  topic_scores,
    }


def evaluate_open_answer(
    question: str,
    student_answer: str,
    expected_answer: str,
    topic: str,
    key_points: list[str] | None = None,
) -> dict:
    """
    Evaluate a free-text / short-answer response using llama3.

    Args:
        question        : The original question text.
        student_answer  : What the student wrote.
        expected_answer : Model answer or key points.
        topic           : Topic context.
        key_points      : Optional list of must-have concepts.

    Returns:
        {
            "score_pct": int (0–100),
            "is_correct": bool,
            "feedback": str,
            "what_was_good": str,
            "what_to_improve": str,
            "correct_answer": str,
        }
    """
    kp_block = (
        f"\nKey points that must appear: {key_points}"
        if key_points else ""
    )
    system = (
        "You are a strict but fair examiner. "
        "Respond ONLY with valid JSON — no explanation, no markdown fences."
    )
    prompt = f"""
Topic: "{topic}"
Question: "{question}"
Expected answer / key points: "{expected_answer}"{kp_block}
Student's answer: "{student_answer}"

Evaluate the student's understanding and return:
{{
  "score_pct": <integer 0-100>,
  "is_correct": <true if score_pct >= 60>,
  "feedback": "1-2 sentence constructive feedback",
  "what_was_good": "What the student got right",
  "what_to_improve": "What to revisit or add",
  "correct_answer": "The ideal complete answer"
}}
"""
    try:
        result = generate_json(prompt, system_prompt=system)
        if isinstance(result, dict) and "score_pct" in result:
            result.setdefault("is_correct",      result["score_pct"] >= 60)
            result.setdefault("feedback",         "")
            result.setdefault("what_was_good",    "")
            result.setdefault("what_to_improve",  "")
            result.setdefault("correct_answer",   expected_answer)
            return result
    except Exception:
        pass

    # Keyword-match fallback
    if key_points:
        hits  = sum(1 for kp in key_points if kp.lower() in student_answer.lower())
        score = int((hits / len(key_points)) * 100)
    else:
        words_match = sum(
            1 for w in expected_answer.lower().split()
            if w in student_answer.lower()
        )
        score = min(100, int((words_match / max(len(expected_answer.split()), 1)) * 100))

    return {
        "score_pct":      score,
        "is_correct":     score >= 60,
        "feedback":       "Answer evaluated based on keyword matching.",
        "what_was_good":  "Some key concepts were present." if score >= 40 else "Keep practising.",
        "what_to_improve":"Try to include more specific details.",
        "correct_answer": expected_answer,
    }


def detect_level_from_score(
    score_pct: int,
    per_question: list[dict] | None = None,
) -> dict:
    """
    Map an assessment score to a student level with reasoning.

    Args:
        score_pct    : Overall score percentage (0–100).
        per_question : Optional per-question results for granular analysis.

    Returns:
        {
            "level": DifficultyLevel,
            "reason": str,
            "confidence": str ("high" | "medium" | "low"),
            "beginner_score": int,
            "intermediate_score": int,
            "advanced_score": int,
        }
    """
    # Map overall score to level
    if score_pct >= 85:
        level      = "Expert"
        confidence = "high"
    elif score_pct >= 70:
        level      = "Advanced"
        confidence = "high"
    elif score_pct >= 50:
        level      = "Intermediate"
        confidence = "medium"
    elif score_pct >= 30:
        level      = "Elementary"
        confidence = "medium"
    else:
        level      = "Beginner"
        confidence = "high"

    # Per-difficulty breakdown if available
    beginner_score     = 0
    intermediate_score = 0
    advanced_score     = 0

    if per_question:
        def _pct(diff: str) -> int:
            qs = [r for r in per_question if r.get("difficulty", "").lower() == diff]
            if not qs:
                return 0
            return int(sum(1 for q in qs if q["is_correct"]) / len(qs) * 100)

        beginner_score     = _pct("beginner")
        intermediate_score = _pct("intermediate")
        advanced_score     = _pct("advanced")

        # Refine level based on per-difficulty breakdown
        if beginner_score < 50:
            level      = "Beginner"
            confidence = "high"
        elif intermediate_score >= 70 and advanced_score >= 50:
            level      = "Advanced"
            confidence = "high"
        elif intermediate_score >= 60:
            level      = "Intermediate"
            confidence = "high"
        elif beginner_score >= 80 and intermediate_score < 50:
            level      = "Elementary"
            confidence = "medium"

    reason = _level_reason(level, score_pct, beginner_score, intermediate_score, advanced_score)

    return {
        "level":              level,
        "reason":             reason,
        "confidence":         confidence,
        "score_pct":          score_pct,
        "beginner_score":     beginner_score,
        "intermediate_score": intermediate_score,
        "advanced_score":     advanced_score,
    }


def _level_reason(
    level: str,
    overall: int,
    beginner: int,
    intermediate: int,
    advanced: int,
) -> str:
    messages = {
        "Beginner":     (
            f"Your overall score of {overall}% suggests you're just getting started. "
            "No worries — everyone begins here! GuruAI will guide you step by step."
        ),
        "Elementary":   (
            f"You scored {overall}% overall and handled beginner topics well ({beginner}%). "
            "You have a foundation to build on!"
        ),
        "Intermediate": (
            f"You scored {overall}% overall with solid performance on beginner ({beginner}%) "
            f"and some intermediate ({intermediate}%) questions. "
            "You're ready to tackle deeper concepts."
        ),
        "Advanced":     (
            f"Great performance! You scored {overall}% overall with strong results across "
            f"beginner ({beginner}%) and intermediate ({intermediate}%) questions. "
            "Your learning path will skip the basics."
        ),
        "Expert":       (
            f"Impressive! You scored {overall}% overall, including advanced questions ({advanced}%). "
            "Your path will focus on mastery and edge cases."
        ),
    }
    return messages.get(level, f"Overall score: {overall}%.")



def analyse_skill_gaps(
    evaluation: dict,
    syllabus: list[dict],
) -> dict:
    """
    Identify skill gaps based on assessment results.

    Args:
        evaluation : Output of evaluate_mcq_answers().
        syllabus   : Full course syllabus.

    Returns:
        {
            "strong_topics":   list of topics with good scores,
            "weak_topics":     list of topics that need work,
            "missing_topics":  list of syllabus topics not yet assessed,
            "recommendations": list of action strings,
        }
    """
    topic_scores   = evaluation.get("topic_scores", {})
    all_syllabus_topics = [
        t for unit in syllabus for t in unit.get("topics", [])
    ]

    strong_topics  = [t for t, s in topic_scores.items() if s >= PASS_THRESHOLD]
    weak_topics    = [t for t, s in topic_scores.items() if s < PASS_THRESHOLD]
    missing_topics = [
        t for t in all_syllabus_topics
        if not any(t.lower() in assessed.lower() or assessed.lower() in t.lower()
                   for assessed in topic_scores)
    ]

    recommendations = []
    if weak_topics:
        recommendations.append(
            f"Focus on: {', '.join(weak_topics[:3])} — these scored below {PASS_THRESHOLD}%."
        )
    if strong_topics:
        recommendations.append(
            f"You can move faster through: {', '.join(strong_topics[:3])}."
        )
    if missing_topics:
        recommendations.append(
            f"Topics not yet assessed: {', '.join(missing_topics[:3])}. "
            "These will be covered in your learning path."
        )

    return {
        "strong_topics":   strong_topics,
        "weak_topics":     weak_topics,
        "missing_topics":  missing_topics[:5],
        "recommendations": recommendations,
    }



def generate_assessment_report(
    evaluation: dict,
    level_result: dict,
    skill_gaps: dict,
    course: str,
    student_name: str = "",
) -> str:
    """
    Generate a human-readable assessment report using llama3.

    Args:
        evaluation   : Output of evaluate_mcq_answers().
        level_result : Output of detect_level_from_score().
        skill_gaps   : Output of analyse_skill_gaps().
        course       : Course name.
        student_name : Optional student name for personalisation.

    Returns:
        Plain text report string.
    """
    name_part = f"for {student_name}" if student_name else ""
    prompt = f"""
Write a concise assessment report {name_part} for the course "{course}".

Assessment results:
- Total questions : {evaluation.get('total', 0)}
- Correct answers : {evaluation.get('correct', 0)}
- Score           : {evaluation.get('score_pct', 0)}%
- Detected level  : {level_result.get('level', 'Beginner')}
- Confidence      : {level_result.get('confidence', 'medium')}
- Beginner score  : {level_result.get('beginner_score', 0)}%
- Intermediate    : {level_result.get('intermediate_score', 0)}%
- Advanced        : {level_result.get('advanced_score', 0)}%

Skill gaps:
- Strong topics  : {', '.join(skill_gaps.get('strong_topics', [])) or 'None yet'}
- Weak topics    : {', '.join(skill_gaps.get('weak_topics', [])) or 'None'}

Write the report in this structure:
1. **Summary** (2 sentences — score and level)
2. **Strengths** (specific topics done well)
3. **Areas to Improve** (specific weak topics with a brief tip)
4. **Your Learning Path** (1-2 sentences on what GuruAI will do next)
5. **Encouragement** (1 warm, motivating sentence)

Be warm, specific, and concise. Under 200 words total.
"""
    try:
        return generate(prompt).strip()
    except Exception:
        # Plain fallback
        level  = level_result.get("level", "Beginner")
        score  = evaluation.get("score_pct", 0)
        weak   = ", ".join(skill_gaps.get("weak_topics", [])[:3]) or "None"
        strong = ", ".join(skill_gaps.get("strong_topics", [])[:3]) or "None"
        return (
            f"**Assessment Complete**\n\n"
            f"Score: {score}% · Detected level: {level}\n\n"
            f"**Strengths:** {strong}\n"
            f"**Needs work:** {weak}\n\n"
            f"Your personalised learning path is ready. Keep going!"
        )



def generate_retest(
    weak_topics: list[str],
    course: str,
    difficulty: DifficultyLevel = "Intermediate",
    n: int = 5,
) -> list[dict]:
    """
    Generate a targeted re-test focused only on weak topics.
    Used when a student wants to retake the assessment after studying.

    Args:
        weak_topics : Topics where the student scored below PASS_THRESHOLD.
        course      : Course name.
        difficulty  : Student's current difficulty level.
        n           : Number of questions.

    Returns:
        List of validated question dicts.
    """
    if not weak_topics:
        return []

    topics_str = "\n".join(f"  - {t}" for t in weak_topics[:8])

    prompt = f"""
Generate a targeted re-test quiz for: "{course}"
Student difficulty level: {difficulty}

The student previously struggled with these topics:
{topics_str}

Generate exactly {n} questions focused ONLY on these weak topics.
Questions should be slightly easier than before to build confidence,
then gradually increase. Include code snippets where relevant.

Return a JSON array:
[
  {{
    "id": 1,
    "difficulty": "{difficulty.lower()}",
    "topic": "One of the weak topics above",
    "question": "Question text (use ```language\\ncode\\n``` for code questions)",
    "code": "raw code (empty if no code)",
    "options": ["A", "B", "C", "D"],
    "answer": "A",
    "explanation": "Why A is correct.",
    "hints": ["Helpful hint 1", "Helpful hint 2"]
  }}
]

Rules:
- Exactly 4 options per question.
- "answer" must match an option exactly.
- Only use topics from the weak topics list.
- Make questions slightly more accessible than before — build confidence.
- Return exactly {n} questions.
"""
    try:
        result = generate_json(prompt, system_prompt=_system_prompt())
        if isinstance(result, list):
            valid = []
            for i, q in enumerate(result):
                if isinstance(q, dict) and _validate_mcq(q):
                    valid.append(_enrich_question(q, i, difficulty.lower(), q.get("topic", course)))
            if valid:
                return valid[:n]
    except Exception:
        pass
    return []


def generate_quick_check(
    topic: str,
    course: str,
    difficulty: DifficultyLevel = "Intermediate",
    n: int = 3,
) -> list[dict]:
    """
    Generate a quick 3-question comprehension check after a tutor explanation.
    Lighter than a full quiz — used inline in the tutor chat flow.

    Args:
        topic      : Topic just explained.
        course     : Course name.
        difficulty : Student's level.
        n          : Number of questions (default 3).

    Returns:
        List of validated question dicts.
    """
    prompt = f"""
Generate {n} quick comprehension-check questions on: "{topic}" (course: "{course}")
Difficulty: {difficulty}

These are short, focused questions to verify the student understood a recent explanation.
Keep them concise and directly testing the core idea of "{topic}".

Return a JSON array:
[
  {{
    "id": 1,
    "difficulty": "{difficulty.lower()}",
    "topic": "{topic}",
    "question": "Short focused question (with code block if applicable)",
    "code": "",
    "options": ["A", "B", "C", "D"],
    "answer": "A",
    "explanation": "Brief explanation.",
    "hints": ["One helpful hint"]
  }}
]

Rules:
- Exactly 4 options. Answer must match.
- Keep questions focused on the single concept just taught.
- Return exactly {n} questions.
"""
    try:
        result = generate_json(prompt, system_prompt=_system_prompt())
        if isinstance(result, list):
            valid = []
            for i, q in enumerate(result):
                if isinstance(q, dict) and _validate_mcq(q):
                    valid.append(_enrich_question(q, i, difficulty.lower(), topic))
            if valid:
                return valid[:n]
    except Exception:
        pass
    return []



def run_diagnostic(
    course: str,
    syllabus: list[dict],
    student_answers: dict[str, str],
    n_questions: int = 5,
    student_name: str = "",
) -> dict:
    """
    Convenience function that runs the complete diagnostic pipeline:
    generate → evaluate → detect level → analyse gaps → generate report.

    Args:
        course          : Course name.
        syllabus        : Parsed syllabus.
        student_answers : {str(question_id): selected_option}.
        n_questions     : Number of diagnostic questions.
        student_name    : Optional name for the report.

    Returns:
        {
            "questions"   : list of question dicts,
            "evaluation"  : evaluate_mcq_answers() output,
            "level_result": detect_level_from_score() output,
            "skill_gaps"  : analyse_skill_gaps() output,
            "report"      : str report,
        }
    """
    # 1. Generate quiz (or accept pre-generated)
    questions = generate_diagnostic_quiz(course, syllabus, n=n_questions)

    # 2. Evaluate answers
    evaluation = evaluate_mcq_answers(questions, student_answers)

    # 3. Detect level
    level_result = detect_level_from_score(
        evaluation["score_pct"],
        evaluation["per_question"],
    )

    # 4. Skill gap analysis
    skill_gaps = analyse_skill_gaps(evaluation, syllabus)

    # 5. Generate report
    report = generate_assessment_report(
        evaluation, level_result, skill_gaps, course, student_name
    )

    return {
        "questions":    questions,
        "evaluation":   evaluation,
        "level_result": level_result,
        "skill_gaps":   skill_gaps,
        "report":       report,
    }