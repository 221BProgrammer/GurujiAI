"""
GuruAI - core/tutor_agent.py
The brain behind all tutoring interactions.
Provides:
  • Topic explanation at a given level
  • Step-by-step breakdowns
  • Analogy-based explanations
  • Concept comparison (X vs Y)
  • Code explanation & generation
  • Doubt resolution (single-turn and multi-turn)
  • Comprehension check questions
  • Summary generation
  • Prerequisite detection
All functions return plain strings (streaming variants yield tokens).
"""

from typing import Generator
from core.llm_client import chat, chat_stream, generate, generate_json


def _base_system(course: str, topic: str, level: str) -> str:
    return f"""You are GuruAI, a warm, expert, and patient AI tutor.
Course : "{course}"
Topic  : "{topic}"
Student level: {level}

Your personality:
- Encouraging and positive — never make the student feel bad for not knowing something.
- Precise but accessible — adjust vocabulary to the student's level.
- Example-driven — always illustrate abstract ideas with concrete examples.
- Socratic — gently guide the student to discover answers rather than just giving them.
- Focused — stay on the topic unless the student explicitly asks to change it.

Formatting rules:
- Use **bold** for key terms when first introduced.
- Use numbered steps for processes.
- Use bullet points only for lists of 3+ unordered items.
- Include working code examples inside triple-backtick blocks when relevant.
- Keep responses scannable — use short paragraphs.
- Never pad the response. Be concise and clear."""


def _level_instruction(level: str) -> str:
    instructions = {
        "Beginner": (
            "Use very simple language. Avoid jargon. "
            "Explain every term. Use analogies from everyday life. "
            "One concept at a time."
        ),
        "Elementary": (
            "Use plain language with minimal jargon. "
            "Introduce technical terms with clear definitions. "
            "Use relatable examples."
        ),
        "Intermediate": (
            "Assume familiarity with basics. Use proper technical vocabulary. "
            "Connect new concepts to what the student already knows. "
            "Include practical use-cases."
        ),
        "Advanced": (
            "Use precise technical language. Go into depth. "
            "Discuss edge cases, trade-offs, and nuance. "
            "Reference related concepts and patterns."
        ),
        "Expert": (
            "Treat the student as a peer. Be highly technical and precise. "
            "Discuss internals, performance implications, and best practices. "
            "Assume strong foundational knowledge."
        ),
    }
    return instructions.get(level, instructions["Intermediate"])



def explain_topic(
    topic: str,
    course: str,
    level: str = "Intermediate",
    context: str = "",
) -> str:
    """
    Generate a full explanation of a topic suited to the student's level.

    Args:
        topic   : The topic to explain (e.g. "Recursion").
        course  : The course context (e.g. "Python").
        level   : Student's difficulty level.
        context : Optional extra context (e.g. previous messages summary).

    Returns:
        Full explanation as a string.
    """
    level_hint = _level_instruction(level)
    system     = _base_system(course, topic, level)

    context_block = f"\nAdditional context: {context}\n" if context else ""
    prompt = (
        f"Please explain '{topic}' clearly and thoroughly.{context_block}\n"
        f"Level instruction: {level_hint}\n\n"
        f"Structure your explanation as:\n"
        f"1. What it is (1–2 sentences)\n"
        f"2. Why it matters / when to use it\n"
        f"3. How it works (step-by-step or conceptually)\n"
        f"4. A concrete example\n"
        f"5. A common mistake or misconception to watch out for\n"
        f"6. One comprehension check question for the student"
    )
    messages = [{"role": "user", "content": prompt}]
    return chat(messages, system_prompt=system)


def explain_topic_stream(
    topic: str,
    course: str,
    level: str = "Intermediate",
    context: str = "",
) -> Generator[str, None, None]:
    """Streaming version of explain_topic. Yields tokens."""
    level_hint = _level_instruction(level)
    system     = _base_system(course, topic, level)

    context_block = f"\nAdditional context: {context}\n" if context else ""
    prompt = (
        f"Please explain '{topic}' clearly and thoroughly.{context_block}\n"
        f"Level instruction: {level_hint}\n\n"
        f"Structure your explanation as:\n"
        f"1. What it is (1–2 sentences)\n"
        f"2. Why it matters / when to use it\n"
        f"3. How it works (step-by-step or conceptually)\n"
        f"4. A concrete example\n"
        f"5. A common mistake or misconception to watch out for\n"
        f"6. One comprehension check question for the student"
    )
    messages = [{"role": "user", "content": prompt}]
    yield from chat_stream(messages, system_prompt=system)


def explain_simply(topic: str, course: str) -> str:
    """
    Re-explain a topic in the simplest possible terms (ELI5 style).
    Use when the student says they're confused.
    """
    system = f"""You are GuruAI, a friendly tutor for "{course}".
Explain as if talking to a 10-year-old with no prior knowledge.
Use a fun analogy from everyday life (food, sports, toys, games).
Keep it under 150 words. Be warm and encouraging."""

    messages = [{"role": "user", "content": f"Explain '{topic}' in the simplest possible way."}]
    return chat(messages, system_prompt=system)


def explain_with_analogy(topic: str, course: str, analogy_domain: str = "everyday life") -> str:
    """
    Explain a topic using an analogy from a specific domain.

    Args:
        analogy_domain: e.g. "cooking", "sports", "building construction"
    """
    system = _base_system(course, topic, "Beginner")
    prompt = (
        f"Explain '{topic}' using an analogy from {analogy_domain}. "
        f"First give the analogy clearly, then map each part of the analogy "
        f"to the actual concept. Be creative and memorable."
    )
    messages = [{"role": "user", "content": prompt}]
    return chat(messages, system_prompt=system)


def step_by_step_breakdown(topic: str, course: str, level: str = "Intermediate") -> str:
    """
    Break down a topic or process into numbered, sequential steps.
    Best for algorithms, procedures, or workflows.
    """
    system = _base_system(course, topic, level)
    prompt = (
        f"Break down '{topic}' into clear, numbered steps. "
        f"Each step should be a single, concrete action or concept. "
        f"After the steps, add a brief 'Why this order matters' note. "
        f"Level: {_level_instruction(level)}"
    )
    messages = [{"role": "user", "content": prompt}]
    return chat(messages, system_prompt=system)


def compare_concepts(
    concept_a: str,
    concept_b: str,
    course: str,
    level: str = "Intermediate",
) -> str:
    """
    Compare two related concepts side by side.
    Returns a structured comparison with similarities, differences, and when to use each.
    """
    system = f"""You are GuruAI, an expert tutor for "{course}".
Level: {level}. {_level_instruction(level)}
Be precise. Use a table or clear structure for the comparison."""

    prompt = (
        f"Compare '{concept_a}' and '{concept_b}' in the context of {course}.\n\n"
        f"Structure your answer as:\n"
        f"1. **{concept_a}** — brief definition\n"
        f"2. **{concept_b}** — brief definition\n"
        f"3. Key similarities\n"
        f"4. Key differences (use a table if helpful)\n"
        f"5. When to use '{concept_a}' vs '{concept_b}'\n"
        f"6. One example showing both in action"
    )
    messages = [{"role": "user", "content": prompt}]
    return chat(messages, system_prompt=system)


def explain_code(
    code_snippet: str,
    language: str = "Python",
    level: str = "Intermediate",
) -> str:
    """
    Explain what a code snippet does, line by line if needed.

    Args:
        code_snippet : The raw code string.
        language     : Programming language.
        level        : Student's level.
    """
    system = f"""You are GuruAI, an expert {language} tutor.
Level: {level}. {_level_instruction(level)}
When explaining code, go line by line for beginners,
or focus on logic and patterns for advanced students."""

    prompt = (
        f"Explain the following {language} code:\n\n"
        f"```{language.lower()}\n{code_snippet}\n```\n\n"
        f"Cover:\n"
        f"1. What this code does overall (1–2 sentences)\n"
        f"2. Line-by-line (or block-by-block) explanation\n"
        f"3. Any important patterns, gotchas, or best-practice notes\n"
        f"4. What the output would be (if applicable)"
    )
    messages = [{"role": "user", "content": prompt}]
    return chat(messages, system_prompt=system)


def generate_code_example(
    topic: str,
    course: str,
    language: str = "Python",
    level: str = "Intermediate",
) -> str:
    """
    Generate a working, well-commented code example for a topic.
    """
    system = f"""You are GuruAI, an expert {language} tutor for "{course}".
Level: {level}. {_level_instruction(level)}
Always generate runnable, correct code with inline comments.
For beginners: add a comment on every non-trivial line.
For advanced: focus on idiomatic, production-quality code."""

    prompt = (
        f"Write a clear, working {language} code example that demonstrates '{topic}'.\n"
        f"Requirements:\n"
        f"- The code must run without errors.\n"
        f"- Add comments explaining each important part.\n"
        f"- After the code block, explain what it does and what the output will be.\n"
        f"- If relevant, show a second variation or improvement."
    )
    messages = [{"role": "user", "content": prompt}]
    return chat(messages, system_prompt=system)



def resolve_doubt(
    doubt: str,
    topic: str,
    course: str,
    level: str = "Intermediate",
    style: str = "standard",
) -> str:
    """
    Answer a specific student doubt in a focused, direct way.

    Args:
        doubt  : The student's question or confusion.
        topic  : Topic the doubt is about.
        course : Course context.
        level  : Student's level.
        style  : One of: standard | simple | expert | eli5 | with_code
    """
    style_map = {
        "standard":  "Clear and textbook-friendly. Include definitions and examples.",
        "simple":    "Very simple words. No jargon. Use an everyday analogy.",
        "expert":    "Technical and precise. Include edge cases and depth.",
        "eli5":      "Explain like I'm 5 years old. Use a fun story or toy analogy.",
        "with_code": "Always include a working, commented code snippet.",
    }
    style_instruction = style_map.get(style, style_map["standard"])

    system = (
        f'You are GuruAI, an expert tutor for "{course}".\n'
        f'The student is studying: "{topic}".\n'
        f"Student level: {level}.\n"
        f"Style: {style_instruction}\n"
        f"Rules:\n"
        f"- Answer ONLY the specific question asked.\n"
        f"- Be concise but complete.\n"
        f"- End with one follow-up question to check understanding."
    )
    messages = [{"role": "user", "content": doubt}]
    return chat(messages, system_prompt=system)


def resolve_doubt_stream(
    doubt: str,
    topic: str,
    course: str,
    level: str = "Intermediate",
    style: str = "standard",
) -> Generator[str, None, None]:
    """Streaming version of resolve_doubt."""
    style_map = {
        "standard":  "Clear and textbook-friendly. Include definitions and examples.",
        "simple":    "Very simple words. No jargon. Use an everyday analogy.",
        "expert":    "Technical and precise. Include edge cases and depth.",
        "eli5":      "Explain like I'm 5 years old. Use a fun story or toy analogy.",
        "with_code": "Always include a working, commented code snippet.",
    }
    style_instruction = style_map.get(style, style_map["standard"])

    system = (
        f'You are GuruAI, an expert tutor for "{course}".\n'
        f'The student is studying: "{topic}".\n'
        f"Student level: {level}.\n"
        f"Style: {style_instruction}\n"
        f"Rules:\n"
        f"- Answer ONLY the specific question asked.\n"
        f"- Be concise but complete.\n"
        f"- End with one follow-up question to check understanding."
    )
    messages = [{"role": "user", "content": doubt}]
    yield from chat_stream(messages, system_prompt=system)


def multi_turn_tutor(
    history: list[dict],
    topic: str,
    course: str,
    level: str = "Intermediate",
) -> Generator[str, None, None]:
    """
    Continue a multi-turn tutoring conversation.
    Streams the next assistant response.

    Args:
        history: List of {"role": "user"/"assistant", "content": "..."} dicts.
                 Must include at least one user message.
        topic, course, level: Context for the system prompt.

    Yields:
        String tokens.
    """
    system = _base_system(course, topic, level)
    yield from chat_stream(history, system_prompt=system)



def generate_comprehension_check(
    topic: str,
    course: str,
    level: str = "Intermediate",
    n: int = 3,
) -> list[dict]:
    """
    Generate n short comprehension-check questions (not full quiz questions).
    These are open-ended or yes/no questions to verify understanding.

    Returns:
        List of {"question": str, "hint": str, "ideal_answer": str}
    """
    system = (
        "You are an expert tutor. "
        "Respond ONLY with valid JSON — no explanation, no markdown fences."
    )
    prompt = (
        f"Generate {n} comprehension-check questions for the topic '{topic}' "
        f"in the course '{course}'. Student level: {level}.\n\n"
        f"These should be short, open-ended questions that reveal whether "
        f"the student truly understands the concept (not just memorised it).\n\n"
        f"Return a JSON array:\n"
        f'[\n  {{"question": "...", "hint": "...", "ideal_answer": "..."}}\n]'
    )
    try:
        result = generate_json(prompt, system_prompt=system)
        if isinstance(result, list):
            return result[:n]
    except Exception:
        pass
    return [
        {
            "question":     f"Can you explain {topic} in your own words?",
            "hint":         "Think about what it does and why it's useful.",
            "ideal_answer": f"A clear, accurate description of {topic}.",
        }
    ]


def evaluate_comprehension(
    question: str,
    student_answer: str,
    ideal_answer: str,
    topic: str,
) -> dict:
    """
    Evaluate a student's free-text answer to a comprehension question.

    Returns:
        {
            "score": int (0–100),
            "understood": bool,
            "feedback": str,
            "what_was_good": str,
            "what_to_improve": str,
        }
    """
    system = (
        "You are a fair and constructive examiner. "
        "Respond ONLY with valid JSON — no explanation, no markdown fences."
    )
    prompt = (
        f"Topic: '{topic}'\n"
        f"Question: '{question}'\n"
        f"Ideal answer: '{ideal_answer}'\n"
        f"Student's answer: '{student_answer}'\n\n"
        f"Evaluate the student's understanding and return:\n"
        f"{{\n"
        f'  "score": <0-100>,\n'
        f'  "understood": <true/false>,\n'
        f'  "feedback": "1-2 sentence constructive feedback",\n'
        f'  "what_was_good": "What the student got right",\n'
        f'  "what_to_improve": "What they should revisit"\n'
        f"}}"
    )
    try:
        result = generate_json(prompt, system_prompt=system)
        if isinstance(result, dict) and "score" in result:
            return result
    except Exception:
        pass
    # Fallback
    words_overlap = sum(
        1 for w in ideal_answer.lower().split()
        if w in student_answer.lower()
    )
    score = min(100, int((words_overlap / max(len(ideal_answer.split()), 1)) * 100))
    return {
        "score":          score,
        "understood":     score >= 60,
        "feedback":       "Answer evaluated based on keyword match.",
        "what_was_good":  "Some key points were present.",
        "what_to_improve":"Try to include more specific details.",
    }


def summarise_topic(
    topic: str,
    course: str,
    level: str = "Intermediate",
    format: str = "bullets",
) -> str:
    """
    Generate a concise summary of a topic.

    Args:
        format: "bullets" | "paragraph" | "flashcard" | "mindmap"
    """
    format_instructions = {
        "bullets":   "Use a bullet-point list of the 5–7 most important things to remember.",
        "paragraph": "Write a dense 3–4 sentence paragraph covering the key ideas.",
        "flashcard": "Write in Q&A flashcard pairs (front: question, back: answer). Generate 5 pairs.",
        "mindmap":   "Output a text-based mind map using indentation to show hierarchy of concepts.",
    }
    instruction = format_instructions.get(format, format_instructions["bullets"])

    system = _base_system(course, topic, level)
    prompt = (
        f"Create a {format} summary of '{topic}'.\n"
        f"Format instruction: {instruction}\n"
        f"Level: {_level_instruction(level)}\n"
        f"Be concise. Focus on what actually matters for the exam or practice."
    )
    messages = [{"role": "user", "content": prompt}]
    return chat(messages, system_prompt=system)



def detect_prerequisites(topic: str, course: str) -> list[str]:
    """
    Ask llama3 what topics a student should know before learning this topic.
    Returns a list of prerequisite topic names.
    """
    system = (
        "You are a curriculum expert. "
        "Respond ONLY with valid JSON — no explanation, no markdown fences."
    )
    prompt = (
        f"What topics should a student already know before learning '{topic}' "
        f"in the course '{course}'?\n\n"
        f"Return a JSON array of prerequisite topic names (strings), "
        f"ordered from most fundamental to least:\n"
        f'["topic1", "topic2", "topic3"]'
    )
    try:
        result = generate_json(prompt, system_prompt=system)
        if isinstance(result, list):
            return [str(t) for t in result[:8]]
    except Exception:
        pass
    return []


def suggest_next_topics(
    mastered_topics: list[str],
    all_topics: list[str],
    course: str,
    n: int = 3,
) -> list[str]:
    """
    Given what the student has mastered, suggest the best next topics to study.
    Returns a list of up to n topic names from all_topics.
    """
    system = (
        "You are a curriculum expert. "
        "Respond ONLY with valid JSON — no explanation, no markdown fences."
    )
    prompt = (
        f"Course: '{course}'\n"
        f"Topics already mastered: {mastered_topics[:15]}\n"
        f"All available topics: {all_topics[:30]}\n\n"
        f"Which {n} topics from the available list should the student study next? "
        f"Consider logical learning progression and prerequisite relationships.\n\n"
        f'Return a JSON array of {n} topic name strings: ["topic1", "topic2"]'
    )
    try:
        result = generate_json(prompt, system_prompt=system)
        if isinstance(result, list):
            return [str(t) for t in result[:n]]
    except Exception:
        pass
    # Fallback: return first n unmastered topics
    return [t for t in all_topics if t not in mastered_topics][:n]


def generate_study_plan(
    topics_remaining: list[str],
    days_available: int,
    course: str,
    level: str = "Intermediate",
) -> str:
    """
    Generate a day-by-day study plan for the remaining topics.

    Args:
        topics_remaining: List of unmastered topic names.
        days_available  : How many days the student has.
        course          : Course name.
        level           : Student's level.
    """
    system = (
        f"You are GuruAI, an expert tutor and study planner for '{course}'. "
        f"Student level: {level}."
    )
    prompt = (
        f"Create a realistic {days_available}-day study plan for these topics:\n"
        f"{chr(10).join(f'- {t}' for t in topics_remaining[:20])}\n\n"
        f"Rules:\n"
        f"- Distribute topics sensibly across {days_available} days.\n"
        f"- Group related topics on the same day.\n"
        f"- Harder topics should get more time.\n"
        f"- Include one revision day at the end.\n"
        f"- Format as: Day N: [topics] — [brief tip for that day]\n"
        f"Keep it motivating and actionable."
    )
    messages = [{"role": "user", "content": prompt}]
    return chat(messages, system_prompt=system)