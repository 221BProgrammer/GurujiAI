"""
GuruAI - core/question_generator.py
Generates all types of practice questions using llama3.
Provides:
  • MCQ (Multiple Choice Questions)
  • True / False
  • Fill in the Blank
  • Short Answer
  • Long Answer / Essay
  • Match the Following
  • Code debugging / completion
  • Mixed question sets
  • Auto-validation of generated questions
  • Answer key generation
"""

import random
from typing import Literal
from core.llm_client import generate_json, generate

QuestionType = Literal[
    "MCQ",
    "True/False",
    "Fill in the Blank",
    "Short Answer",
    "Long Answer",
    "Match the Following",
    "Code Debug",
    "Code Completion",
]

DifficultyLevel = Literal["beginner", "intermediate", "advanced"]


def _system_prompt() -> str:
    return (
        "You are an expert question designer for educational assessments. "
        "Respond ONLY with valid JSON — no explanation, no markdown fences, "
        "no preamble, no trailing text."
    )


def _validate_mcq(q: dict) -> bool:
    """Check that an MCQ has exactly 4 options and the answer is among them."""
    return (
        isinstance(q.get("options"), list)
        and len(q["options"]) == 4
        and q.get("answer") in q["options"]
        and bool(q.get("question"))
        and bool(q.get("explanation"))
    )


def _validate_tf(q: dict) -> bool:
    return (
        bool(q.get("question"))
        and q.get("answer") in ["True", "False"]
        and bool(q.get("explanation"))
    )


def _validate_fitb(q: dict) -> bool:
    return (
        "___" in q.get("question", "")
        and bool(q.get("answer"))
        and bool(q.get("explanation"))
    )


def _validate_short(q: dict) -> bool:
    return bool(q.get("question")) and bool(q.get("answer"))


def _validate_question(q: dict, qtype: str) -> bool:
    validators = {
        "MCQ":              _validate_mcq,
        "True/False":       _validate_tf,
        "Fill in the Blank":_validate_fitb,
        "Short Answer":     _validate_short,
        "Long Answer":      _validate_short,
        "Match the Following": lambda q: isinstance(q.get("pairs"), list) and len(q["pairs"]) >= 3,
        "Code Debug":       lambda q: bool(q.get("question")) and bool(q.get("buggy_code")) and bool(q.get("fixed_code")),
        "Code Completion":  lambda q: bool(q.get("question")) and bool(q.get("incomplete_code")) and bool(q.get("answer")),
    }
    validator = validators.get(qtype, _validate_short)
    return validator(q)


def _base_question_fields(q: dict, idx: int, qtype: str, difficulty: str, topic: str) -> dict:
    """Ensure every question has the standard metadata fields."""
    q.setdefault("id",         idx + 1)
    q.setdefault("type",       qtype)
    q.setdefault("difficulty", difficulty)
    q.setdefault("topic",      topic)
    q.setdefault("options",    [])
    q.setdefault("explanation","")
    q.setdefault("hints",      [])
    return q



def generate_mcq(
    topic: str,
    course: str,
    difficulty: DifficultyLevel = "intermediate",
    n: int = 5,
) -> list[dict]:
    """
    Generate n Multiple Choice Questions on a topic.

    Each question has:
        id, type, difficulty, topic, question,
        options (list of 4), answer, explanation, hints

    Returns:
        Validated list of MCQ dicts.
    """
    prompt = f"""
Generate {n} multiple-choice questions on: "{topic}" (course: "{course}").
Difficulty: {difficulty}.

Return a JSON array:
[
  {{
    "question": "What does X do?",
    "options": ["Option A", "Option B", "Option C", "Option D"],
    "answer": "Option A",
    "explanation": "Because...",
    "hints": ["Think about...", "Remember that..."]
  }}
]

Rules:
- Exactly 4 options per question.
- "answer" must exactly match one of the options.
- Distractors (wrong options) must be plausible, not obviously wrong.
- No trick questions. Questions must be clear and unambiguous.
- Vary the position of the correct answer (don't always make it the first option).
- Cover different aspects of "{topic}".
- Difficulty {difficulty}: {"simple recall and basic concepts" if difficulty == "beginner"
  else "application and understanding" if difficulty == "intermediate"
  else "analysis, synthesis, and edge cases"}.
"""
    try:
        result = generate_json(prompt, system_prompt=_system_prompt())
        if isinstance(result, list):
            valid = [
                _base_question_fields(q, i, "MCQ", difficulty, topic)
                for i, q in enumerate(result)
                if isinstance(q, dict) and _validate_mcq(q)
            ]
            return valid[:n]
    except Exception:
        pass
    return []



def generate_true_false(
    topic: str,
    course: str,
    difficulty: DifficultyLevel = "intermediate",
    n: int = 5,
) -> list[dict]:
    """
    Generate n True/False questions.

    Each question has:
        id, type, difficulty, topic, question,
        answer ("True" or "False"), explanation
    """
    prompt = f"""
Generate {n} True/False questions on: "{topic}" (course: "{course}").
Difficulty: {difficulty}.

Return a JSON array:
[
  {{
    "question": "Statement that is true or false.",
    "answer": "True",
    "explanation": "This is true/false because..."
  }}
]

Rules:
- Roughly half should be True and half False.
- Statements must be factually precise — no ambiguity.
- False statements should be subtly wrong, not obviously incorrect.
- "answer" must be exactly "True" or "False" (capitalised, no punctuation).
- Explanations must state clearly why the statement is true or false.
"""
    try:
        result = generate_json(prompt, system_prompt=_system_prompt())
        if isinstance(result, list):
            valid = [
                _base_question_fields(q, i, "True/False", difficulty, topic)
                for i, q in enumerate(result)
                if isinstance(q, dict) and _validate_tf(q)
            ]
            return valid[:n]
    except Exception:
        pass
    return []



def generate_fill_in_the_blank(
    topic: str,
    course: str,
    difficulty: DifficultyLevel = "intermediate",
    n: int = 5,
) -> list[dict]:
    """
    Generate n Fill-in-the-Blank questions.

    Each question has:
        id, type, difficulty, topic, question (with ___ for blank),
        answer (the word/phrase), explanation, hints
    """
    prompt = f"""
Generate {n} fill-in-the-blank questions on: "{topic}" (course: "{course}").
Difficulty: {difficulty}.

Return a JSON array:
[
  {{
    "question": "The ___ is used to store key-value pairs in Python.",
    "answer": "dictionary",
    "explanation": "A dictionary stores data as key-value pairs.",
    "hints": ["It starts with the letter 'd'", "Also written as {{}}"]
  }}
]

Rules:
- Use exactly one ___ per question.
- The blank must replace a key technical term or concept.
- "answer" must be the exact word or short phrase that fills the blank.
- The sentence with the blank filled in must be grammatically correct.
- Hints should guide without giving away the answer.
- Make the surrounding context informative enough to answer correctly.
"""
    try:
        result = generate_json(prompt, system_prompt=_system_prompt())
        if isinstance(result, list):
            valid = [
                _base_question_fields(q, i, "Fill in the Blank", difficulty, topic)
                for i, q in enumerate(result)
                if isinstance(q, dict) and _validate_fitb(q)
            ]
            return valid[:n]
    except Exception:
        pass
    return []



def generate_short_answer(
    topic: str,
    course: str,
    difficulty: DifficultyLevel = "intermediate",
    n: int = 5,
) -> list[dict]:
    """
    Generate n short-answer questions (1–3 sentence expected answer).

    Each question has:
        id, type, difficulty, topic, question,
        answer (model answer), key_points (list), explanation
    """
    prompt = f"""
Generate {n} short-answer questions on: "{topic}" (course: "{course}").
Difficulty: {difficulty}.

Return a JSON array:
[
  {{
    "question": "What is the purpose of X?",
    "answer": "X is used to... It helps by...",
    "key_points": ["Point 1", "Point 2", "Point 3"],
    "explanation": "A full explanation for grading reference."
  }}
]

Rules:
- Questions should require a 1–3 sentence answer.
- "answer" is the ideal model answer.
- "key_points" lists the concepts that MUST appear in a correct answer.
- Questions should test understanding, not just memorisation.
- Avoid yes/no questions — ask "what", "how", "why", "explain".
"""
    try:
        result = generate_json(prompt, system_prompt=_system_prompt())
        if isinstance(result, list):
            valid = []
            for i, q in enumerate(result):
                if isinstance(q, dict) and _validate_short(q):
                    q.setdefault("key_points", [])
                    valid.append(_base_question_fields(q, i, "Short Answer", difficulty, topic))
            return valid[:n]
    except Exception:
        pass
    return []



def generate_long_answer(
    topic: str,
    course: str,
    difficulty: DifficultyLevel = "advanced",
    n: int = 3,
) -> list[dict]:
    """
    Generate n long-answer / essay-style questions.

    Each question has:
        id, type, difficulty, topic, question,
        answer (detailed model answer), marking_scheme, word_limit
    """
    prompt = f"""
Generate {n} long-answer / essay questions on: "{topic}" (course: "{course}").
Difficulty: {difficulty}.

Return a JSON array:
[
  {{
    "question": "Discuss the role of X in Y. Use examples to support your answer.",
    "answer": "A detailed model answer of 150-200 words.",
    "marking_scheme": ["Point 1 (2 marks)", "Point 2 (2 marks)", "Example (1 mark)"],
    "word_limit": 200
  }}
]

Rules:
- Questions must require deep understanding, analysis, or synthesis.
- Model answer should be comprehensive but concise.
- Marking scheme should show how marks are distributed.
- Word limit should be realistic (150–300 words).
- Questions should be open-ended and allow for some creativity in response.
"""
    try:
        result = generate_json(prompt, system_prompt=_system_prompt())
        if isinstance(result, list):
            valid = []
            for i, q in enumerate(result):
                if isinstance(q, dict) and bool(q.get("question")):
                    q.setdefault("marking_scheme", [])
                    q.setdefault("word_limit", 200)
                    valid.append(_base_question_fields(q, i, "Long Answer", difficulty, topic))
            return valid[:n]
    except Exception:
        pass
    return []



def generate_match_the_following(
    topic: str,
    course: str,
    difficulty: DifficultyLevel = "intermediate",
    n_pairs: int = 5,
) -> dict | None:
    """
    Generate a Match-the-Following question with n_pairs items.

    Returns a single question dict:
        {
            id, type, difficulty, topic, question,
            pairs: [{"left": "...", "right": "..."}],
            shuffled_right: [...],   # right column shuffled for display
            explanation
        }
    """
    prompt = f"""
Generate a match-the-following question with {n_pairs} pairs on: "{topic}" (course: "{course}").
Difficulty: {difficulty}.

Return a single JSON object:
{{
  "question": "Match the following terms with their correct descriptions.",
  "pairs": [
    {{"left": "Term 1", "right": "Description of Term 1"}},
    {{"left": "Term 2", "right": "Description of Term 2"}}
  ],
  "explanation": "Brief explanation of how to approach this matching."
}}

Rules:
- Exactly {n_pairs} pairs.
- "left" items should be terms, concepts, or names.
- "right" items should be definitions, descriptions, or values.
- All right-side items should be of similar length to avoid obvious matching.
- Pairs must be unambiguous — each left matches exactly one right.
"""
    try:
        result = generate_json(prompt, system_prompt=_system_prompt())
        if isinstance(result, dict) and isinstance(result.get("pairs"), list):
            pairs = result["pairs"]
            shuffled = [p["right"] for p in pairs]
            random.shuffle(shuffled)
            result["shuffled_right"] = shuffled
            result.setdefault("id",         1)
            result.setdefault("type",       "Match the Following")
            result.setdefault("difficulty", difficulty)
            result.setdefault("topic",      topic)
            result.setdefault("options",    [])
            result.setdefault("answer",     {p["left"]: p["right"] for p in pairs})
            result.setdefault("explanation","")
            return result
    except Exception:
        pass
    return None



def generate_code_debug(
    topic: str,
    course: str,
    language: str = "Python",
    difficulty: DifficultyLevel = "intermediate",
    n: int = 3,
) -> list[dict]:
    """
    Generate n code-debugging questions: show broken code, student must find + fix the bug.

    Each question has:
        id, type, difficulty, topic, question,
        buggy_code, fixed_code, bug_description, explanation
    """
    prompt = f"""
Generate {n} code-debugging questions on: "{topic}" (course: "{course}").
Language: {language}. Difficulty: {difficulty}.

Return a JSON array:
[
  {{
    "question": "The following {language} code has a bug. Find and fix it.",
    "buggy_code": "def add(a, b):\\n    return a - b",
    "fixed_code":  "def add(a, b):\\n    return a + b",
    "bug_description": "The subtraction operator was used instead of addition.",
    "explanation": "The function should add a and b, but '-' was used instead of '+'."
  }}
]

Rules:
- Each buggy_code snippet must have exactly ONE clear bug.
- Bug types to use: logic error, syntax error, wrong operator, off-by-one,
  wrong variable name, missing return, infinite loop, wrong data type.
- fixed_code must be correct and runnable.
- bug_description must be concise (1 sentence).
- Bugs should be related to the topic "{topic}".
- Difficulty {difficulty}: {"simple single-line bugs" if difficulty == "beginner"
  else "logic bugs spanning 3-5 lines" if difficulty == "intermediate"
  else "subtle bugs requiring deep understanding"}.
"""
    try:
        result = generate_json(prompt, system_prompt=_system_prompt())
        if isinstance(result, list):
            valid = []
            for i, q in enumerate(result):
                if (isinstance(q, dict)
                        and q.get("buggy_code")
                        and q.get("fixed_code")):
                    q.setdefault("question",        f"Find and fix the bug in this {language} code.")
                    q.setdefault("bug_description", "")
                    q.setdefault("explanation",     "")
                    q.setdefault("options",         [])
                    q.setdefault("answer",          q["fixed_code"])
                    valid.append(_base_question_fields(q, i, "Code Debug", difficulty, topic))
            return valid[:n]
    except Exception:
        pass
    return []



def generate_code_completion(
    topic: str,
    course: str,
    language: str = "Python",
    difficulty: DifficultyLevel = "intermediate",
    n: int = 3,
) -> list[dict]:
    """
    Generate n code-completion questions: show partial code, student fills the gaps.

    Each question has:
        id, type, difficulty, topic, question,
        incomplete_code (with # TODO comments),
        answer (complete working code), explanation
    """
    prompt = f"""
Generate {n} code-completion questions on: "{topic}" (course: "{course}").
Language: {language}. Difficulty: {difficulty}.

Return a JSON array:
[
  {{
    "question": "Complete the following {language} function to achieve X.",
    "incomplete_code": "def greet(name):\\n    # TODO: return a greeting string\\n    pass",
    "answer": "def greet(name):\\n    return f'Hello, {{name}}!'",
    "explanation": "The function should return a formatted greeting string using an f-string."
  }}
]

Rules:
- incomplete_code must have clear # TODO comments marking what needs to be filled.
- The student should complete 1–3 missing parts per question.
- "answer" must be the complete, correct, runnable version.
- Questions must be directly related to "{topic}".
- Difficulty {difficulty}: {"complete a single line" if difficulty == "beginner"
  else "complete a function body" if difficulty == "intermediate"
  else "implement a complete algorithm or class method"}.
"""
    try:
        result = generate_json(prompt, system_prompt=_system_prompt())
        if isinstance(result, list):
            valid = []
            for i, q in enumerate(result):
                if (isinstance(q, dict)
                        and q.get("incomplete_code")
                        and q.get("answer")):
                    q.setdefault("explanation", "")
                    q.setdefault("options",     [])
                    valid.append(_base_question_fields(q, i, "Code Completion", difficulty, topic))
            return valid[:n]
    except Exception:
        pass
    return []



def generate_mixed_quiz(
    topic: str,
    course: str,
    difficulty: DifficultyLevel = "intermediate",
    total: int = 10,
    types: list[QuestionType] | None = None,
    language: str = "Python",
) -> list[dict]:
    """
    Generate a mixed quiz combining multiple question types.

    Args:
        topic      : Topic to generate questions about.
        course     : Course context.
        difficulty : Difficulty level.
        total      : Total number of questions.
        types      : List of question types to include.
                     Defaults to [MCQ, True/False, Fill in the Blank, Short Answer].
        language   : Programming language (used for code question types).

    Returns:
        Flat list of question dicts, mixed and shuffled.
    """
    if types is None:
        types = ["MCQ", "True/False", "Fill in the Blank", "Short Answer"]

    # Distribute questions proportionally
    n_each  = max(1, total // len(types))
    leftover = total - (n_each * len(types))

    all_questions: list[dict] = []

    generators = {
        "MCQ":               lambda n: generate_mcq(topic, course, difficulty, n),
        "True/False":        lambda n: generate_true_false(topic, course, difficulty, n),
        "Fill in the Blank": lambda n: generate_fill_in_the_blank(topic, course, difficulty, n),
        "Short Answer":      lambda n: generate_short_answer(topic, course, difficulty, n),
        "Long Answer":       lambda n: generate_long_answer(topic, course, difficulty, n),
        "Code Debug":        lambda n: generate_code_debug(topic, course, language, difficulty, n),
        "Code Completion":   lambda n: generate_code_completion(topic, course, language, difficulty, n),
        "Match the Following": lambda n: (
            [generate_match_the_following(topic, course, difficulty)]
            if generate_match_the_following(topic, course, difficulty) else []
        ),
    }

    for i, qtype in enumerate(types):
        n = n_each + (1 if i < leftover else 0)
        gen = generators.get(qtype)
        if gen:
            questions = gen(n)
            all_questions.extend(questions)

    # Re-index IDs
    for idx, q in enumerate(all_questions):
        q["id"] = idx + 1

    return all_questions



def generate_multi_topic_quiz(
    topics: list[str],
    course: str,
    difficulty: DifficultyLevel = "intermediate",
    n_per_topic: int = 2,
    q_type: QuestionType = "MCQ",
) -> list[dict]:
    """
    Generate questions spanning multiple topics (e.g. for a unit test).

    Args:
        topics      : List of topic names to cover.
        n_per_topic : Number of questions per topic.
        q_type      : Question type to use for all topics.

    Returns:
        Flat list of questions ordered by topic, then shuffled.
    """
    generators = {
        "MCQ":               lambda t, n: generate_mcq(t, course, difficulty, n),
        "True/False":        lambda t, n: generate_true_false(t, course, difficulty, n),
        "Fill in the Blank": lambda t, n: generate_fill_in_the_blank(t, course, difficulty, n),
        "Short Answer":      lambda t, n: generate_short_answer(t, course, difficulty, n),
    }
    gen = generators.get(q_type, generators["MCQ"])

    all_questions: list[dict] = []
    for topic in topics[:10]:     # cap at 10 topics per call
        qs = gen(topic, n_per_topic)
        all_questions.extend(qs)

    random.shuffle(all_questions)
    for idx, q in enumerate(all_questions):
        q["id"] = idx + 1

    return all_questions



def generate_answer_key(questions: list[dict]) -> list[dict]:
    """
    Extract a clean answer key from a list of question dicts.

    Returns:
        List of {"id": int, "type": str, "answer": str/dict, "explanation": str}
    """
    key = []
    for q in questions:
        entry = {
            "id":          q.get("id"),
            "type":        q.get("type", "MCQ"),
            "topic":       q.get("topic", ""),
            "answer":      q.get("answer", ""),
            "explanation": q.get("explanation", ""),
        }
        # For Match the Following, answer is a dict
        if q.get("type") == "Match the Following" and q.get("pairs"):
            entry["answer"] = {p["left"]: p["right"] for p in q["pairs"]}
        # For Code questions, include both buggy and fixed
        if q.get("type") == "Code Debug":
            entry["buggy_code"] = q.get("buggy_code", "")
            entry["fixed_code"] = q.get("fixed_code", "")
        key.append(entry)
    return key



def auto_grade(
    questions: list[dict],
    student_answers: dict[str, str],
    topic: str = "",
) -> dict:
    """
    Auto-grade a set of answers against the question bank.
    MCQ, True/False, and Fill-in-the-Blank are graded exactly.
    Short/Long answers use AI grading via llama3.

    Args:
        questions      : List of question dicts.
        student_answers: Dict of {str(question_id): student_answer_string}.
        topic          : Topic context for AI grading.

    Returns:
        {
            "total":          int,
            "correct":        int,
            "score_pct":      int,
            "per_question":   list of grading result dicts,
            "feedback":       str  (overall feedback),
        }
    """
    results      = []
    total_score  = 0
    total_weight = 0

    weight_map = {
        "MCQ":               1,
        "True/False":        1,
        "Fill in the Blank": 1,
        "Short Answer":      2,
        "Long Answer":       3,
        "Match the Following": 2,
        "Code Debug":        2,
        "Code Completion":   2,
    }

    for q in questions:
        qid     = str(q.get("id", ""))
        qtype   = q.get("type", "MCQ")
        ua      = student_answers.get(qid, "").strip()
        weight  = weight_map.get(qtype, 1)
        total_weight += weight

        result = {
            "id":           q.get("id"),
            "type":         qtype,
            "topic":        q.get("topic", topic),
            "question":     q.get("question", ""),
            "user_answer":  ua,
            "correct_answer": q.get("answer", ""),
            "weight":       weight,
            "score":        0,
            "is_correct":   False,
            "feedback":     "",
            "explanation":  q.get("explanation", ""),
        }

        if qtype in ("MCQ", "True/False"):
            is_correct       = (ua == q.get("answer", ""))
            result["score"]      = weight if is_correct else 0
            result["is_correct"] = is_correct
            result["feedback"]   = (
                "Correct!" if is_correct
                else f"Incorrect. The correct answer is: {q.get('answer', '')}"
            )

        elif qtype == "Fill in the Blank":
            # Case-insensitive, strip punctuation
            ua_clean  = ua.lower().strip(".,;:?!")
            ans_clean = str(q.get("answer", "")).lower().strip(".,;:?!")
            is_correct = (ua_clean == ans_clean)
            result["score"]      = weight if is_correct else 0
            result["is_correct"] = is_correct
            result["feedback"]   = (
                "Correct!" if is_correct
                else f"Incorrect. The answer is: {q.get('answer', '')}"
            )

        elif qtype == "Match the Following":
            # student_answers for this type should be JSON string of {left: right} dict
            try:
                import json
                ua_dict  = json.loads(ua) if ua else {}
                correct  = q.get("answer", {})
                matches  = sum(1 for k, v in ua_dict.items() if correct.get(k) == v)
                score    = int((matches / max(len(correct), 1)) * weight)
                result["score"]      = score
                result["is_correct"] = score == weight
                result["feedback"]   = f"{matches}/{len(correct)} pairs matched correctly."
            except Exception:
                result["feedback"] = "Could not parse match answer."

        elif qtype in ("Short Answer", "Long Answer", "Code Debug", "Code Completion"):
            if not ua:
                result["feedback"] = "No answer provided."
            else:
                system = (
                    "You are a strict but fair examiner. "
                    "Respond ONLY with valid JSON — no explanation, no markdown fences."
                )
                expected = q.get("answer", "")
                if qtype == "Code Debug":
                    expected = q.get("fixed_code", expected)

                grade_prompt = f"""
Topic: "{q.get('topic', topic)}"
Question: "{q.get('question', '')}"
Expected answer / key points: "{expected}"
Student's answer: "{ua}"

Grade this and return:
{{
  "score_pct": <0-100 integer>,
  "is_correct": <true if score_pct >= 60>,
  "feedback": "1-2 sentence constructive feedback",
  "what_was_good": "What they got right",
  "what_to_improve": "What to revisit"
}}
"""
                try:
                    grade = generate_json(grade_prompt, system_prompt=system)
                    if isinstance(grade, dict):
                        pct              = grade.get("score_pct", 0)
                        result["score"]      = int((pct / 100) * weight)
                        result["is_correct"] = grade.get("is_correct", False)
                        result["feedback"]   = grade.get("feedback", "")
                        result["what_was_good"]    = grade.get("what_was_good", "")
                        result["what_to_improve"]  = grade.get("what_to_improve", "")
                except Exception:
                    # Keyword fallback
                    kp = q.get("key_points", [])
                    if kp:
                        hits  = sum(1 for kw in kp if kw.lower() in ua.lower())
                        score = int((hits / len(kp)) * weight)
                    else:
                        score = weight // 2
                    result["score"]      = score
                    result["is_correct"] = score >= weight * 0.6
                    result["feedback"]   = "Answer evaluated based on key-point matching."

        total_score += result["score"]
        results.append(result)

    score_pct = int((total_score / max(total_weight, 1)) * 100)

    # Overall feedback
    if score_pct >= 80:
        overall_fb = "Excellent work! You've demonstrated strong understanding of the topic."
    elif score_pct >= 60:
        overall_fb = "Good effort! A few areas need more practice — check the review below."
    elif score_pct >= 40:
        overall_fb = "You're getting there! Revisit the topics you struggled with."
    else:
        overall_fb = "Keep going! Review the explanations carefully and try again."

    return {
        "total":        total_weight,
        "correct":      sum(1 for r in results if r["is_correct"]),
        "score_pct":    score_pct,
        "per_question": results,
        "feedback":     overall_fb,
    }