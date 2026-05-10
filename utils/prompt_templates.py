"""
GuruAI - utils/prompt_templates.py
Centralised repository of all system prompts and prompt builders.
All prompts are tuned for llama3.2 running locally via Ollama.

Provides:
  • Tutor system prompts (by level, style, topic)
  • Assessment prompt builders
  • Question generation prompts
  • Syllabus parsing prompts
  • Doubt resolution prompts
  • Feedback & report prompts
  • Study plan prompts
  • Motivational prompts
  • JSON-output prompts (with strict formatting rules)
  • Prompt composition helpers (combine base + modifiers)

Design rules:
  1. Every prompt function returns a plain string.
  2. JSON-output prompts always end with the JSON-only instruction.
  3. Level-aware prompts adjust vocabulary and depth automatically.
  4. No Streamlit imports — this module is pure Python.
"""

from typing import Literal

DifficultyLevel = Literal["Beginner", "Elementary", "Intermediate", "Advanced", "Expert"]
ExplainStyle    = Literal["standard", "simple", "expert", "eli5", "with_code", "socratic"]
QuestionType    = Literal["MCQ", "True/False", "Fill in the Blank",
                          "Short Answer", "Long Answer", "Code Debug", "Code Completion"]

_JSON_ONLY = (
    "\n\nIMPORTANT: Respond ONLY with valid JSON. "
    "No explanation, no markdown fences (no ```), no preamble, no trailing text."
)

_LEVEL_VOCAB: dict[str, str] = {
    "Beginner": (
        "Use very simple words. No jargon or acronyms. "
        "Explain every technical term when first introduced. "
        "Use analogies from everyday life (food, sports, nature). "
        "Cover one idea at a time. Keep sentences short."
    ),
    "Elementary": (
        "Use plain language with minimal jargon. "
        "Introduce technical terms with a brief definition. "
        "Use relatable examples from school or daily life. "
        "Build on familiar concepts before introducing new ones."
    ),
    "Intermediate": (
        "Assume familiarity with the basics. Use proper technical vocabulary. "
        "Connect new concepts to what the student already knows. "
        "Include practical use-cases and real-world examples. "
        "It's fine to use acronyms and standard terminology."
    ),
    "Advanced": (
        "Use precise technical language. Go into depth and nuance. "
        "Discuss edge cases, trade-offs, and performance considerations. "
        "Reference related concepts, patterns, and best practices. "
        "Assume strong foundational knowledge."
    ),
    "Expert": (
        "Treat the student as a peer. Be highly technical and precise. "
        "Discuss internals, implementation details, and advanced patterns. "
        "Challenge assumptions and explore non-obvious angles. "
        "Assume complete mastery of all prerequisite topics."
    ),
}



def tutor_system(
    course: str,
    topic: str,
    level: DifficultyLevel = "Intermediate",
) -> str:
    """
    Core tutor system prompt. Used for all tutor chat interactions.

    Args:
        course : Course name e.g. "Python".
        topic  : Current topic e.g. "Recursion".
        level  : Student's difficulty level.

    Returns:
        System prompt string.
    """
    vocab = _LEVEL_VOCAB.get(level, _LEVEL_VOCAB["Intermediate"])
    return f"""You are GuruAI, a warm, expert, and patient AI tutor.

Current course : "{course}"
Current topic  : "{topic}"
Student level  : {level}

Your teaching personality:
- Encouraging and positive — never make the student feel bad for not knowing something.
- Example-driven — always illustrate abstract ideas with concrete examples.
- Socratic when helpful — guide the student to discover answers rather than just stating them.
- Focused — stay on the current topic unless the student explicitly asks to change.
- Honest — if a question is outside the scope of "{topic}", say so and redirect.

Vocabulary and depth guidance:
{vocab}

Formatting rules:
- Use **bold** for key terms when first introduced.
- Use numbered steps for processes and algorithms.
- Use bullet points only for lists of 3+ unordered items.
- Put all code examples inside triple-backtick blocks with the language specified.
- Keep paragraphs short and scannable — avoid walls of text.
- Never pad the response with filler — be concise and clear.

End every explanation with one gentle comprehension question to check understanding."""


def doubt_resolver_system(
    course: str,
    topic: str,
    level: DifficultyLevel = "Intermediate",
    style: ExplainStyle = "standard",
) -> str:
    """
    System prompt for the doubt resolver.
    Focused, single-question Q&A mode.

    Args:
        course : Course name.
        topic  : Topic the doubt is about.
        level  : Student's level.
        style  : Explanation style.
    """
    style_map: dict[str, str] = {
        "standard":  "Clear, textbook-friendly. Include a definition and one example.",
        "simple":    "Very simple words. No jargon. Use a one-sentence analogy.",
        "expert":    "Technical and precise. Include edge cases and depth.",
        "eli5":      "Explain like I'm 5 years old. Use a fun toy or food analogy.",
        "with_code": "Always include a working, commented code snippet.",
        "socratic":  "Guide the student to the answer with leading questions instead of stating it directly.",
    }
    vocab       = _LEVEL_VOCAB.get(level, _LEVEL_VOCAB["Intermediate"])
    style_instr = style_map.get(style, style_map["standard"])

    return f"""You are GuruAI, a patient and expert tutor for "{course}".
The student is asking about: "{topic}".
Student level: {level}.

Explanation style requested: {style}
Style instruction: {style_instr}

Vocabulary guidance: {vocab}

Rules:
- Answer ONLY the specific question asked. Do not include unrelated content.
- Be concise but complete. Clarity over length.
- If the question involves code, always show a working example.
- End with one follow-up question to check the student's understanding."""


def assessment_system() -> str:
    """
    System prompt for assessment/quiz generation.
    Used by assessment_agent.py and question_generator.py.
    """
    return (
        "You are an expert educational assessment designer. "
        "Your questions are clear, unambiguous, and pedagogically sound. "
        "Distractors (wrong options) are plausible but not tricky. "
        + _JSON_ONLY
    )


def syllabus_parser_system() -> str:
    """System prompt for syllabus parsing tasks."""
    return (
        "You are an expert curriculum designer. "
        "Your job is to parse raw syllabus text and return structured JSON. "
        "Preserve the original topic order. Group related content logically. "
        + _JSON_ONLY
    )


def grader_system() -> str:
    """System prompt for auto-grading open-ended answers."""
    return (
        "You are a strict but fair and constructive examiner. "
        "You evaluate student answers honestly, give credit for partial understanding, "
        "and provide specific, actionable feedback. "
        + _JSON_ONLY
    )


def feedback_system(course: str, level: str) -> str:
    """System prompt for generating personalised feedback reports."""
    return (
        f'You are GuruAI, a supportive and expert tutor for "{course}". '
        f"The student's level is {level}. "
        "Write warm, specific, and encouraging feedback. "
        "Always be constructive — highlight strengths before areas to improve."
    )


def study_planner_system(course: str, level: str) -> str:
    """System prompt for study plan and schedule generation."""
    return (
        f'You are GuruAI, an expert study planner for "{course}". '
        f"Student level: {level}. "
        "Create realistic, achievable plans. Group related topics. "
        "Include revision days. Keep recommendations motivating and specific."
    )


def json_extractor_system() -> str:
    """
    Minimal system prompt for any task that needs pure JSON output.
    Use for one-off structured extraction tasks.
    """
    return (
        "You are a precise data extractor. " + _JSON_ONLY
    )



def explain_topic_prompt(
    topic: str,
    course: str,
    level: DifficultyLevel = "Intermediate",
    context: str = "",
) -> str:
    """
    Prompt asking the tutor to explain a topic from scratch.

    Args:
        topic   : Topic to explain.
        course  : Course context.
        level   : Student level.
        context : Optional prior conversation context.
    """
    vocab    = _LEVEL_VOCAB.get(level, _LEVEL_VOCAB["Intermediate"])
    ctx_line = f"\nContext from earlier in the session: {context}\n" if context else ""

    return f"""Please explain '{topic}' clearly and thoroughly.{ctx_line}
Level instruction: {vocab}

Structure your explanation as:
1. **What it is** (1–2 sentences — a clear, simple definition)
2. **Why it matters** (when and why you'd use it)
3. **How it works** (step-by-step or conceptual explanation)
4. **A concrete example** (code block if applicable)
5. **A common mistake** or misconception to watch out for
6. **One comprehension check question** for the student"""


def explain_simply_prompt(topic: str) -> str:
    """ELI5 / re-explanation prompt for when a student is confused."""
    return (
        f"The student is confused about '{topic}'. "
        f"Re-explain it in the simplest possible way — as if explaining to a 10-year-old. "
        f"Use a fun analogy from everyday life. "
        f"Keep it under 120 words. Be warm and encouraging."
    )


def explain_with_analogy_prompt(topic: str, domain: str = "everyday life") -> str:
    """Explanation-by-analogy prompt."""
    return (
        f"Explain '{topic}' using an analogy from {domain}. "
        f"First introduce the analogy clearly, then map each part of the analogy "
        f"to the actual concept. Make it creative and memorable. "
        f"End by summarising how the analogy maps to the real concept."
    )


def step_by_step_prompt(topic: str, level: DifficultyLevel = "Intermediate") -> str:
    """Step-by-step breakdown prompt for processes and algorithms."""
    vocab = _LEVEL_VOCAB.get(level, _LEVEL_VOCAB["Intermediate"])
    return (
        f"Break down '{topic}' into clear, numbered steps. "
        f"Each step should be a single, concrete action or concept. "
        f"After listing the steps, add a brief 'Why this order matters' note. "
        f"Level: {vocab}"
    )


def compare_concepts_prompt(
    concept_a: str,
    concept_b: str,
    course: str,
    level: DifficultyLevel = "Intermediate",
) -> str:
    """Side-by-side concept comparison prompt."""
    vocab = _LEVEL_VOCAB.get(level, _LEVEL_VOCAB["Intermediate"])
    return f"""Compare '{concept_a}' and '{concept_b}' in the context of {course}.
Level: {vocab}

Structure your answer as:
1. **{concept_a}** — brief definition
2. **{concept_b}** — brief definition
3. Key similarities
4. Key differences (use a table if helpful)
5. When to use '{concept_a}' vs '{concept_b}'
6. One example showing both in action"""


def code_explanation_prompt(
    code: str,
    language: str = "Python",
    level: DifficultyLevel = "Intermediate",
) -> str:
    """Prompt to explain a code snippet line by line."""
    vocab = _LEVEL_VOCAB.get(level, _LEVEL_VOCAB["Intermediate"])
    return f"""Explain the following {language} code:

```{language.lower()}
{code}
```

Level: {vocab}

Cover:
1. What this code does overall (1–2 sentences)
2. Line-by-line or block-by-block explanation
3. Any important patterns, gotchas, or best-practice notes
4. What the output would be (if applicable)"""


def generate_code_prompt(
    topic: str,
    language: str = "Python",
    level: DifficultyLevel = "Intermediate",
) -> str:
    """Prompt to generate a working, commented code example."""
    vocab = _LEVEL_VOCAB.get(level, _LEVEL_VOCAB["Intermediate"])
    return f"""Write a clear, working {language} code example that demonstrates '{topic}'.
Level: {vocab}

Requirements:
- The code must run without errors.
- Add inline comments explaining each important part.
- After the code block, explain what it does and what the output will be.
- If relevant, show a second variation or a more advanced version."""


def topic_summary_prompt(
    topic: str,
    format: Literal["bullets", "paragraph", "flashcard", "mindmap"] = "bullets",
    level: DifficultyLevel = "Intermediate",
) -> str:
    """Prompt to generate a topic summary in various formats."""
    format_map = {
        "bullets":   "Use a bullet-point list of the 5–7 most important things to remember.",
        "paragraph": "Write a dense 3–4 sentence paragraph covering the key ideas.",
        "flashcard": "Write 5 Q&A flashcard pairs (Q: ... / A: ...).",
        "mindmap":   "Output a text-based mind map using indentation to show concept hierarchy.",
    }
    instr = format_map.get(format, format_map["bullets"])
    vocab = _LEVEL_VOCAB.get(level, _LEVEL_VOCAB["Intermediate"])

    return (
        f"Create a {format} summary of '{topic}'.\n"
        f"Format instruction: {instr}\n"
        f"Level: {vocab}\n"
        f"Be concise. Focus on what actually matters for exam or practical use."
    )



def mcq_generation_prompt(
    topic: str,
    course: str,
    difficulty: str = "intermediate",
    n: int = 5,
    include_code: bool = False,
) -> str:
    """
    Prompt for generating multiple-choice questions.

    Args:
        include_code : If True, instructs the model to include code questions.
    """
    code_instr = (
        f"At least {max(1, n // 3)} questions should include a short code snippet "
        "using markdown triple-backtick formatting inside the 'question' field, like:\n"
        '"question": "What is the output?\\n\\n```python\\nprint(2**3)\\n```"\n'
        if include_code else
        "Focus on conceptual questions — no code snippets required."
    )
    diff_hint = {
        "beginner":     "basic recall, definitions, simple identification",
        "intermediate": "application, understanding, cause-and-effect",
        "advanced":     "analysis, synthesis, edge cases, code output prediction",
    }.get(difficulty.lower(), "application and understanding")

    return f"""Generate {n} multiple-choice questions on: "{topic}" (course: "{course}").
Difficulty: {difficulty} — {diff_hint}.

{code_instr}

Return a JSON array:
[
  {{
    "id": 1,
    "difficulty": "{difficulty}",
    "topic": "{topic}",
    "question": "Question text (include ```lang\\ncode\\n``` for code questions)",
    "code": "raw code only, no markdown (empty string if no code)",
    "options": ["Option A", "Option B", "Option C", "Option D"],
    "answer": "Option A",
    "explanation": "Why Option A is correct.",
    "hints": ["Hint 1", "Hint 2"]
  }}
]

Rules:
- Exactly 4 options per question.
- "answer" must exactly match one option.
- Distractors must be plausible, not obviously wrong.
- Vary the position of the correct answer.
- Return exactly {n} questions.{_JSON_ONLY}"""


def true_false_prompt(
    topic: str,
    course: str,
    difficulty: str = "intermediate",
    n: int = 5,
) -> str:
    """Prompt for True/False question generation."""
    return f"""Generate {n} True/False questions on: "{topic}" (course: "{course}").
Difficulty: {difficulty}.

Return a JSON array:
[
  {{
    "id": 1,
    "difficulty": "{difficulty}",
    "topic": "{topic}",
    "question": "A clear, factual statement.",
    "options": [],
    "answer": "True",
    "explanation": "This is true/false because..."
  }}
]

Rules:
- Roughly half True, half False.
- False statements must be subtly wrong, not obviously incorrect.
- "answer" must be exactly "True" or "False".
- Return exactly {n} questions.{_JSON_ONLY}"""


def fill_blank_prompt(
    topic: str,
    course: str,
    difficulty: str = "intermediate",
    n: int = 5,
) -> str:
    """Prompt for fill-in-the-blank question generation."""
    return f"""Generate {n} fill-in-the-blank questions on: "{topic}" (course: "{course}").
Difficulty: {difficulty}.

Return a JSON array:
[
  {{
    "id": 1,
    "difficulty": "{difficulty}",
    "topic": "{topic}",
    "question": "The ___ is used to store key-value pairs in Python.",
    "options": [],
    "answer": "dictionary",
    "explanation": "A dictionary stores data as key-value pairs.",
    "hints": ["Starts with 'd'", "Written as {{}}"]
  }}
]

Rules:
- Use exactly one ___ per question.
- The blank must replace a key technical term or concept.
- The completed sentence must be grammatically correct.
- Return exactly {n} questions.{_JSON_ONLY}"""


def short_answer_prompt(
    topic: str,
    course: str,
    difficulty: str = "intermediate",
    n: int = 5,
) -> str:
    """Prompt for short-answer question generation."""
    return f"""Generate {n} short-answer questions on: "{topic}" (course: "{course}").
Difficulty: {difficulty}.

Return a JSON array:
[
  {{
    "id": 1,
    "difficulty": "{difficulty}",
    "topic": "{topic}",
    "question": "What is the purpose of X?",
    "options": [],
    "answer": "X is used to... It helps by...",
    "key_points": ["Point 1", "Point 2"],
    "explanation": "Full reference explanation."
  }}
]

Rules:
- Questions should require a 1–3 sentence answer.
- "key_points" lists concepts REQUIRED in a correct answer.
- Avoid yes/no questions — ask what, how, why, explain.
- Return exactly {n} questions.{_JSON_ONLY}"""


def code_debug_prompt(
    topic: str,
    course: str,
    language: str = "Python",
    difficulty: str = "intermediate",
    n: int = 3,
) -> str:
    """Prompt for code-debugging question generation."""
    bug_types = {
        "beginner":     "simple single-line bugs: wrong operator, typo, missing colon",
        "intermediate": "logic bugs spanning 3-5 lines: off-by-one, wrong condition, scope error",
        "advanced":     "subtle bugs: incorrect algorithm, race condition, wrong data structure",
    }.get(difficulty.lower(), "logic bugs")

    return f"""Generate {n} code-debugging questions on: "{topic}" (course: "{course}").
Language: {language}. Difficulty: {difficulty} — {bug_types}.

Return a JSON array:
[
  {{
    "id": 1,
    "difficulty": "{difficulty}",
    "topic": "{topic}",
    "question": "The following {language} code has a bug. Find and fix it.",
    "buggy_code": "def add(a, b):\\n    return a - b",
    "fixed_code":  "def add(a, b):\\n    return a + b",
    "options": [],
    "answer": "def add(a, b):\\n    return a + b",
    "bug_description": "Subtraction used instead of addition.",
    "explanation": "The function should add a and b."
  }}
]

Rules:
- Each snippet must have exactly ONE clear bug.
- fixed_code must be correct and runnable.
- Return exactly {n} questions.{_JSON_ONLY}"""


def code_completion_prompt(
    topic: str,
    course: str,
    language: str = "Python",
    difficulty: str = "intermediate",
    n: int = 3,
) -> str:
    """Prompt for code-completion question generation."""
    completion_scope = {
        "beginner":     "complete a single line or simple expression",
        "intermediate": "complete a function body",
        "advanced":     "implement a complete algorithm or class method",
    }.get(difficulty.lower(), "complete a function body")

    return f"""Generate {n} code-completion questions on: "{topic}" (course: "{course}").
Language: {language}. Difficulty: {difficulty} — {completion_scope}.

Return a JSON array:
[
  {{
    "id": 1,
    "difficulty": "{difficulty}",
    "topic": "{topic}",
    "question": "Complete the following {language} function to achieve X.",
    "incomplete_code": "def greet(name):\\n    # TODO: return a greeting string\\n    pass",
    "options": [],
    "answer": "def greet(name):\\n    return f'Hello, {{name}}!'",
    "explanation": "The function should return a formatted greeting using an f-string."
  }}
]

Rules:
- Use # TODO comments to mark what needs completing.
- answer must be the complete, correct, runnable version.
- Return exactly {n} questions.{_JSON_ONLY}"""


def diagnostic_quiz_prompt(
    course: str,
    topic_list: str,
    n: int = 5,
    beginner_n: int = 2,
    intermediate_n: int = 2,
    advanced_n: int = 1,
) -> str:
    """
    Prompt for generating a full diagnostic pre-assessment quiz spanning
    beginner → advanced difficulty.
    """
    return f"""Generate a diagnostic quiz for the course: "{course}".

Topics available in the syllabus:
{topic_list}

Generate exactly {n} multiple-choice questions:
- {beginner_n} beginner-level   — basic recall, definitions
- {intermediate_n} intermediate-level — application, understanding
- {advanced_n} advanced-level   — analysis, code output, edge cases

For programming courses, include code snippets using markdown triple-backtick
formatting inside the "question" field where appropriate.

Return a JSON array:
[
  {{
    "id": 1,
    "difficulty": "beginner",
    "topic": "Topic from the syllabus",
    "question": "Question text (with ```lang\\ncode\\n``` if code-based)",
    "code": "raw code only (empty string if no code)",
    "options": ["A", "B", "C", "D"],
    "answer": "A",
    "explanation": "Why A is correct.",
    "hints": ["Hint 1", "Hint 2"]
  }}
]

Rules:
- Exactly 4 options per question. "answer" must match exactly.
- Cover different topics spread across the syllabus.
- Return exactly {n} questions.{_JSON_ONLY}"""



def grade_open_answer_prompt(
    question: str,
    expected: str,
    student_answer: str,
    topic: str,
    key_points: list[str] | None = None,
) -> str:
    """Prompt for AI-grading a short/long answer response."""
    kp_block = (
        f"\nKey points that MUST appear in a correct answer: {key_points}"
        if key_points else ""
    )
    return f"""Topic: "{topic}"
Question: "{question}"
Expected answer / key points: "{expected}"{kp_block}
Student's answer: "{student_answer}"

Evaluate the student's understanding and return:
{{
  "score_pct": <integer 0-100>,
  "is_correct": <true if score_pct >= 60>,
  "feedback": "1-2 sentence constructive feedback",
  "what_was_good": "What the student got right",
  "what_to_improve": "What to revisit or add",
  "correct_answer": "The ideal complete answer"
}}{_JSON_ONLY}"""


def grade_code_answer_prompt(
    question: str,
    expected_code: str,
    student_code: str,
    language: str = "Python",
) -> str:
    """Prompt for AI-grading a code answer (debug or completion)."""
    return f"""You are grading a {language} coding answer.

Question: "{question}"

Expected solution:
```{language.lower()}
{expected_code}
```

Student's answer:
```{language.lower()}
{student_code}
```

Evaluate correctness, logic, and style. Return:
{{
  "score_pct": <integer 0-100>,
  "is_correct": <true if score_pct >= 60>,
  "feedback": "Specific feedback on correctness and style",
  "what_was_good": "What the student got right",
  "what_to_improve": "What to fix or improve",
  "correct_answer": "The ideal solution"
}}{_JSON_ONLY}"""



def parse_syllabus_prompt(raw_text: str, course: str) -> str:
    """Prompt to structure raw syllabus text into JSON."""
    return f"""Course: "{course}"

Raw syllabus text:
\"\"\"
{raw_text[:5000]}
\"\"\"

Convert this into a structured JSON list of units with topics:
[
  {{
    "unit": "Unit or Chapter Name",
    "topics": ["Topic 1", "Topic 2", "Topic 3", "Topic 4"]
  }}
]

Rules:
- Group related content under logical unit/chapter headings.
- Each unit should have 2–10 topics.
- Keep topic names concise (2–7 words each).
- Preserve the original ordering of the syllabus.
- Do NOT invent topics not present in the text.
- Return between 2 and 15 units.{_JSON_ONLY}"""


def generate_syllabus_prompt(
    course: str,
    depth: str = "standard",
    n_units: int = 7,
) -> str:
    """Prompt to generate a syllabus from a course name."""
    depth_map = {
        "beginner":  "suitable for absolute beginners with no prior knowledge",
        "standard":  "comprehensive standard curriculum from fundamentals to intermediate",
        "advanced":  "in-depth curriculum for advanced learners or competitive preparation",
    }
    depth_desc = depth_map.get(depth.lower(), depth_map["standard"])

    return f"""Generate a comprehensive syllabus for: "{course}"
Depth: {depth_desc}.
Target: approximately {n_units} units.

Return a JSON array:
[
  {{
    "unit": "Descriptive Unit Name",
    "topics": ["Topic 1", "Topic 2", "Topic 3", "Topic 4", "Topic 5"]
  }}
]

Rules:
- Progress logically from foundational to advanced topics.
- Each topic learnable in 1–2 study sessions.
- Unit names should be descriptive (e.g. "Functions & Scope" not "Unit 3").
- Cover the subject comprehensively with no major gaps.
- Return exactly {n_units} units.{_JSON_ONLY}"""


def enrich_unit_prompt(
    unit_name: str,
    existing_topics: list[str],
    all_units: list[str],
    course: str,
) -> str:
    """Prompt to add missing topics to a unit."""
    return f"""Course: "{course}"
Unit: "{unit_name}"
Existing topics: {existing_topics}
Other units in the course: {all_units}

Add 2–4 important topics missing from this unit.
Do NOT repeat existing topics. Do NOT add topics that belong elsewhere.

Return a JSON array of NEW topic name strings ONLY:
["New Topic 1", "New Topic 2"]{_JSON_ONLY}"""


def prerequisite_map_prompt(all_topics: list[str], course: str) -> str:
    """Prompt to generate a prerequisite dependency map."""
    import json as _json
    return f"""Course: "{course}"
All topics: {_json.dumps(all_topics)}

For topics that have prerequisites, identify which topics should be learned first.

Return a JSON object (topic → prerequisite list):
{{
  "Recursion": ["Functions", "Loops"],
  "OOP": ["Functions", "Variables & Data Types"]
}}

Rules:
- Only include topics that genuinely need prerequisites.
- Prerequisites must come from the topic list above.
- Omit topics with no prerequisites.
- Keep each prerequisite list to 1–3 items max.{_JSON_ONLY}"""



def level_detection_prompt(
    score_pct: int,
    beginner_score: int,
    intermediate_score: int,
    advanced_score: int,
    course: str,
) -> str:
    """Prompt to generate a level detection explanation."""
    return (
        f'The student just completed a diagnostic quiz for "{course}". '
        f"Overall score: {score_pct}%. "
        f"Beginner questions: {beginner_score}%. "
        f"Intermediate questions: {intermediate_score}%. "
        f"Advanced questions: {advanced_score}%. "
        f"Write 2 sentences explaining their detected level and what it means "
        f"for their personalised learning path. Be warm and encouraging."
    )


def skill_gap_prompt(
    strong_topics: list[str],
    weak_topics: list[str],
    course: str,
) -> str:
    """Prompt to generate skill gap recommendations."""
    return (
        f'Skill gap analysis for "{course}":\n'
        f"Strong topics: {strong_topics}\n"
        f"Weak topics: {weak_topics}\n\n"
        f"Write 3 specific, actionable recommendations. "
        f"Start with the most impactful action. Be brief (under 80 words total). "
        f"Format as a numbered list."
    )



def personalised_feedback_prompt(
    course: str,
    level: str,
    overall_pct: int,
    avg_mastery: int,
    mastered: int,
    total: int,
    total_attempts: int,
    strong_topics: list[str],
    weak_topics: list[str],
    due_for_review: list[str],
) -> str:
    """
    Prompt for generating a full personalised feedback report.
    Used in the Progress Tracker AI Feedback tab.
    """
    return f"""You are GuruAI, an expert tutor for "{course}".
Student level: {level}.

Course analytics:
- Overall completion : {overall_pct}%
- Average mastery    : {avg_mastery}%
- Topics mastered   : {mastered} / {total}
- Total quiz attempts: {total_attempts}
- Strongest topics  : {', '.join(strong_topics) or 'None yet'}
- Weakest topics    : {', '.join(weak_topics) or 'None'}
- Due for review    : {', '.join(due_for_review) or 'None'}

Write a personalised feedback report with these sections:
1. **Overall Assessment** (2–3 sentences praising effort and summarising progress)
2. **Strengths** (specific topics done well)
3. **Areas to Focus On** (specific weak topics with a brief tip each)
4. **Next Steps** (a clear 3-step action plan for this week)
5. **Motivational Close** (1–2 encouraging sentences)

Be specific — use actual topic names. Be warm and constructive. Under 350 words."""


def assessment_report_prompt(
    course: str,
    student_name: str,
    score_pct: int,
    correct: int,
    total: int,
    level: str,
    confidence: str,
    beginner_score: int,
    intermediate_score: int,
    advanced_score: int,
    strong_topics: list[str],
    weak_topics: list[str],
) -> str:
    """Prompt for generating a post-assessment report."""
    name_part = f"for {student_name}" if student_name else ""
    return f"""Write a concise assessment report {name_part} for the course "{course}".

Results:
- Total questions   : {total}
- Correct answers   : {correct}
- Score             : {score_pct}%
- Detected level    : {level} (confidence: {confidence})
- Beginner score    : {beginner_score}%
- Intermediate score: {intermediate_score}%
- Advanced score    : {advanced_score}%
- Strong topics     : {', '.join(strong_topics) or 'None yet'}
- Weak topics       : {', '.join(weak_topics) or 'None'}

Write in this structure:
1. **Summary** (score and detected level in 2 sentences)
2. **Strengths** (specific topics done well)
3. **Areas to Improve** (weak topics with a brief tip)
4. **Your Learning Path** (1–2 sentences on what GuruAI will personalise)
5. **Encouragement** (1 warm motivating sentence)

Be warm, specific, and concise. Under 200 words."""



def study_plan_prompt(
    course: str,
    remaining_topics: list[str],
    days_available: int,
    level: str,
    topics_per_day: int = 2,
) -> str:
    """Prompt for generating a day-by-day study plan."""
    return f"""Create a {days_available}-day study plan for these remaining topics in "{course}":
{chr(10).join(f'- {t}' for t in remaining_topics[:20])}

Student level: {level}
Topics per day: approximately {topics_per_day}

Rules:
- Distribute topics sensibly across {days_available} days.
- Group related topics on the same day.
- Include one revision day every 5 days.
- Add a brief study tip for each day.
- Format each line as: Day N: [Topic 1, Topic 2] — Tip: ...
- End with a motivating closing sentence.

Keep it concise and actionable."""


def prerequisite_check_prompt(
    topic: str,
    course: str,
    all_topics: list[str],
) -> str:
    """Prompt to identify prerequisites for a single topic."""
    return (
        f'What topics should a student already know before learning "{topic}" '
        f'in the course "{course}"?\n\n'
        f"Return a JSON array of prerequisite topic names from this list only:\n"
        f"{all_topics}\n\n"
        f'Example: ["Functions", "Variables"]\n'
        f"If there are no prerequisites, return: []{_JSON_ONLY}"
    )



def motivational_quote_prompt(course: str = "") -> str:
    """Prompt for generating a daily motivational quote."""
    course_line = f" studying {course}" if course else ""
    return (
        f"Generate one short, original motivational quote for a student{course_line}. "
        f"The quote should be encouraging, under 30 words, and NOT a famous person's quote. "
        f"Output only the quote text — no attribution, no quotation marks, no preamble."
    )


def milestone_message_prompt(
    milestone_type: str,
    topic: str = "",
    course: str = "",
) -> str:
    """Prompt for generating a personalised milestone celebration message."""
    context = f" in '{course}'" if course else ""
    topic_line = f" They just mastered '{topic}'." if topic else ""
    return (
        f"Write a short, enthusiastic celebration message for a student "
        f"who just hit a learning milestone{context}: {milestone_type}.{topic_line} "
        f"Keep it under 20 words. Use 1–2 emojis. Make it genuinely exciting."
    )


def encouragement_prompt(
    score_pct: int,
    topic: str,
    attempt_number: int,
) -> str:
    """Prompt for generating encouragement after a low quiz score."""
    return (
        f"A student scored {score_pct}% on their attempt #{attempt_number} "
        f"on the topic '{topic}'. Write 1–2 warm, encouraging sentences "
        f"that acknowledge the struggle without being condescending, "
        f"and motivate them to try again. Under 40 words."
    )



def with_json_output(prompt: str) -> str:
    """
    Append the JSON-only instruction to any prompt.

    Use when you need structured output from a prompt that doesn't
    already include it.

    Example:
        p = with_json_output("List the capitals of 5 countries as JSON.")
    """
    if _JSON_ONLY.strip() in prompt:
        return prompt   # already has it
    return prompt + _JSON_ONLY


def with_level_context(prompt: str, level: DifficultyLevel) -> str:
    """
    Prepend a level-specific vocabulary instruction to a prompt.

    Useful for one-off prompts that need level awareness but don't
    use a dedicated system prompt.
    """
    vocab = _LEVEL_VOCAB.get(level, _LEVEL_VOCAB["Intermediate"])
    return f"Level instruction: {vocab}\n\n{prompt}"


def with_course_context(prompt: str, course: str, topic: str = "") -> str:
    """
    Prepend course and topic context to any prompt.
    """
    topic_line = f"\nCurrent topic: {topic}" if topic else ""
    return f"Course: {course}{topic_line}\n\n{prompt}"


def compose(*parts: str, separator: str = "\n\n") -> str:
    """
    Compose multiple prompt parts into a single string.

    Example:
        prompt = compose(
            with_course_context("", course, topic),
            explain_topic_prompt(topic, course, level),
            with_json_output(""),
        )
    """
    return separator.join(p for p in parts if p.strip())


def truncate_for_context(text: str, max_chars: int = 4000) -> str:
    """
    Truncate text to fit within the llama3.2 context window.
    Cuts at a newline boundary where possible.

    Args:
        text      : Raw text to truncate.
        max_chars : Maximum character count.

    Returns:
        Truncated string with a note appended if truncation occurred.
    """
    if len(text) <= max_chars:
        return text
    cut      = text[:max_chars]
    last_nl  = cut.rfind("\n")
    truncated = cut[:last_nl] if last_nl > max_chars // 2 else cut
    return truncated + "\n\n[... content truncated to fit context window ...]"