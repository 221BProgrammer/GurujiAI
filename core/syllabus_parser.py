"""
GuruAI - core/syllabus_parser.py
Parses syllabi from multiple input sources into a structured topic tree.
Provides:
  • PDF text extraction (pdfplumber → pypdf fallback)
  • Image OCR via llama3 vision
  • Raw text / paste parsing
  • URL content fetching & parsing
  • AI-powered structuring into unit → topic hierarchy
  • Post-processing: deduplication, ordering, enrichment
  • Validation & repair of malformed AI output
  • Export to JSON / Markdown
"""

import io
import json
import re
import time
from typing import Literal

from core.llm_client import generate_json, generate

SourceType = Literal["pdf", "image", "text", "url", "auto"]

# Standard unit dict shape
# {"unit": str, "topics": list[str]}
SyllabusUnit = dict

MAX_TEXT_CHARS   = 6000   # chars sent to LLM (keep within context window)
MIN_TOPICS       = 2      # minimum topics per unit
MAX_UNITS        = 15     # cap to avoid noise
MAX_TOPICS_UNIT  = 10     # cap topics per unit
MIN_UNITS        = 2      # at least 2 units for a valid syllabus



def _clean_text(text: str) -> str:
    """Remove excessive whitespace, page headers/footers, and non-printable chars."""
    # Drop lines that look like page numbers (e.g. "Page 3 of 12", "- 5 -")
    lines = text.splitlines()
    cleaned = []
    for line in lines:
        stripped = line.strip()
        if re.match(r"^(page\s*\d+|\d+\s*of\s*\d+|\-\s*\d+\s*\-)$", stripped, re.IGNORECASE):
            continue
        if len(stripped) < 2:
            continue
        cleaned.append(stripped)
    return "\n".join(cleaned)


def _truncate(text: str, max_chars: int = MAX_TEXT_CHARS) -> str:
    """Truncate text to max_chars, cutting at a newline boundary if possible."""
    if len(text) <= max_chars:
        return text
    cut = text[:max_chars]
    last_nl = cut.rfind("\n")
    return cut[:last_nl] if last_nl > max_chars // 2 else cut


def _normalise_unit(raw: dict) -> dict | None:
    """
    Normalise a raw unit dict. Handles alternate key names from AI output.
    Returns None if the unit is unusable.
    """
    # Accept various key names for 'unit'
    unit_name = (
        raw.get("unit")
        or raw.get("chapter")
        or raw.get("module")
        or raw.get("section")
        or raw.get("name")
        or raw.get("title")
    )
    # Accept various key names for 'topics'
    topics_raw = (
        raw.get("topics")
        or raw.get("subtopics")
        or raw.get("lessons")
        or raw.get("items")
        or raw.get("contents")
        or []
    )
    if not unit_name or not isinstance(topics_raw, list):
        return None

    # Flatten nested topic objects to strings
    topics = []
    for t in topics_raw:
        if isinstance(t, str) and t.strip():
            topics.append(t.strip())
        elif isinstance(t, dict):
            # e.g. {"name": "Recursion"} or {"topic": "Recursion"}
            name = t.get("name") or t.get("topic") or t.get("title") or ""
            if name:
                topics.append(str(name).strip())

    # Deduplicate while preserving order
    seen: set[str] = set()
    unique_topics  = []
    for t in topics:
        key = t.lower()
        if key not in seen:
            seen.add(key)
            unique_topics.append(t)

    # Cap and floor
    unique_topics = unique_topics[:MAX_TOPICS_UNIT]
    if len(unique_topics) < MIN_TOPICS:
        return None

    return {"unit": str(unit_name).strip(), "topics": unique_topics}


def _validate_and_repair(raw_list: list, course: str = "") -> list[SyllabusUnit]:
    """
    Validate a raw list of unit dicts.
    Repairs what can be repaired, drops what cannot.
    """
    if not isinstance(raw_list, list):
        return []

    units   : list[SyllabusUnit] = []
    seen_units: set[str] = set()

    for item in raw_list:
        if not isinstance(item, dict):
            continue
        normalised = _normalise_unit(item)
        if normalised is None:
            continue
        unit_key = normalised["unit"].lower()
        if unit_key in seen_units:
            continue     # skip duplicate units
        seen_units.add(unit_key)
        units.append(normalised)
        if len(units) >= MAX_UNITS:
            break

    return units


def _fallback_syllabus(course: str) -> list[SyllabusUnit]:
    """Return a minimal generic syllabus when all parsing fails."""
    return [
        {"unit": "Introduction",      "topics": [f"Overview of {course}", "Key concepts", "Prerequisites"]},
        {"unit": "Core Concepts",     "topics": ["Fundamentals", "Theory", "Practical application"]},
        {"unit": "Intermediate",      "topics": ["Deeper topics", "Problem solving", "Case studies"]},
        {"unit": "Advanced",          "topics": ["Expert techniques", "Real-world projects", "Best practices"]},
        {"unit": "Review & Practice", "topics": ["Mock tests", "Past questions", "Revision strategy"]},
    ]



def extract_text_from_pdf(file_bytes: bytes) -> str:
    """
    Extract plain text from a PDF file.
    Tries pdfplumber first (better layout), falls back to pypdf.

    Args:
        file_bytes: Raw bytes of the PDF file.

    Returns:
        Extracted text string, or "" on failure.
    """
    text = ""

    try:
        import pdfplumber
        with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
            page_texts = []
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    page_texts.append(page_text)
            text = "\n".join(page_texts)
        if text.strip():
            return _clean_text(text)
    except Exception:
        pass

    try:
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(file_bytes))
        pages  = [page.extract_text() or "" for page in reader.pages]
        text   = "\n".join(pages)
        if text.strip():
            return _clean_text(text)
    except Exception:
        pass

    try:
        import PyPDF2
        reader = PyPDF2.PdfReader(io.BytesIO(file_bytes))
        pages  = [page.extract_text() or "" for page in reader.pages]
        text   = "\n".join(pages)
        return _clean_text(text)
    except Exception:
        pass

    return ""


def extract_text_from_image(file_bytes: bytes, mime_type: str = "image/jpeg") -> str:
    """
    Extract text from a syllabus image using llama3's vision capability.
    Falls back to empty string if vision is unavailable.

    Args:
        file_bytes : Raw image bytes.
        mime_type  : MIME type e.g. "image/png", "image/jpeg".

    Returns:
        Transcribed text string.
    """
    import base64
    import requests

    b64 = base64.b64encode(file_bytes).decode()

    prompt = (
        "This is an image of a course syllabus, study plan, or curriculum document. "
        "Transcribe ALL visible text exactly as it appears. "
        "Preserve all headings, subheadings, bullet points, numbering, and structure. "
        "Do not summarise or interpret — output only the raw text you see."
    )

    payload = {
        "model": "llama3",
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {
                        "type":      "image_url",
                        "image_url": f"data:{mime_type};base64,{b64}",
                    },
                ],
            }
        ],
        "stream": False,
    }

    try:
        r = requests.post(
            "http://localhost:11434/api/chat",
            json    = payload,
            timeout = 90,
        )
        r.raise_for_status()
        text = r.json()["message"]["content"]
        return _clean_text(text)
    except Exception:
        return ""


def fetch_text_from_url(url: str, timeout: int = 15) -> str:
    """
    Fetch and extract plain text from a web URL (e.g. a university course page).

    Args:
        url     : The URL to fetch.
        timeout : Request timeout in seconds.

    Returns:
        Extracted plain text string.
    """
    try:
        import requests
        from html.parser import HTMLParser

        class _TextExtractor(HTMLParser):
            def __init__(self):
                super().__init__()
                self._skip_tags = {"script", "style", "nav", "footer", "header"}
                self._current_skip = False
                self.text_parts: list[str] = []

            def handle_starttag(self, tag, attrs):
                if tag in self._skip_tags:
                    self._current_skip = True

            def handle_endtag(self, tag):
                if tag in self._skip_tags:
                    self._current_skip = False

            def handle_data(self, data):
                if not self._current_skip:
                    stripped = data.strip()
                    if stripped:
                        self.text_parts.append(stripped)

        headers = {
            "User-Agent": "Mozilla/5.0 (GuruAI Syllabus Parser)"
        }
        response = requests.get(url, headers=headers, timeout=timeout)
        response.raise_for_status()

        parser = _TextExtractor()
        parser.feed(response.text)
        raw = "\n".join(parser.text_parts)
        return _clean_text(raw)

    except Exception:
        return ""



def _structure_with_ai(raw_text: str, course: str) -> list[SyllabusUnit]:
    """
    Core AI call: send raw text to llama3 and get structured JSON back.

    Args:
        raw_text : Cleaned, truncated source text.
        course   : Course name for context.

    Returns:
        Validated list of SyllabusUnit dicts.
    """
    system = (
        "You are an expert curriculum designer. "
        "Your job is to parse raw syllabus text and return a structured JSON list. "
        "Respond ONLY with valid JSON — no explanation, no markdown fences, no preamble."
    )
    prompt = f"""
Course: "{course}"

Raw syllabus text:
\"\"\"
{raw_text}
\"\"\"

Convert this into a structured JSON list of units with topics. Use this exact format:
[
  {{
    "unit": "Unit or Chapter Name",
    "topics": ["Topic 1", "Topic 2", "Topic 3", "Topic 4"]
  }}
]

Rules:
- Group related content under logical unit/chapter headings.
- Each unit should have {MIN_TOPICS}–{MAX_TOPICS_UNIT} topics.
- Keep topic names concise (2–7 words each).
- Preserve the original ordering of the syllabus.
- If the text contains chapter/module numbers, include them in the unit name.
- Do NOT invent topics not present in the text.
- Return between {MIN_UNITS} and {MAX_UNITS} units.
"""
    try:
        result = generate_json(prompt, system_prompt=system)
        validated = _validate_and_repair(result, course)
        if len(validated) >= MIN_UNITS:
            return validated
    except Exception:
        pass
    return []


def _generate_from_name(course: str, depth: str = "standard", n_units: int = 7) -> list[SyllabusUnit]:
    """
    Generate a syllabus purely from the course name — no source text needed.

    Args:
        course  : Course or subject name.
        depth   : "beginner" | "standard" | "advanced"
        n_units : Target number of units.

    Returns:
        List of SyllabusUnit dicts.
    """
    depth_instructions = {
        "beginner": (
            "Suitable for absolute beginners with no prior knowledge. "
            "Start from the very basics and progress gradually."
        ),
        "standard": (
            "Comprehensive standard curriculum covering the full subject "
            "from fundamentals to intermediate topics."
        ),
        "advanced": (
            "In-depth curriculum for advanced learners or competitive preparation. "
            "Include advanced concepts, edge cases, and real-world applications."
        ),
    }
    depth_hint = depth_instructions.get(depth, depth_instructions["standard"])

    system = (
        "You are an expert curriculum designer. "
        "Respond ONLY with valid JSON — no explanation, no markdown fences."
    )
    prompt = f"""
Generate a comprehensive syllabus for: "{course}"
{depth_hint}
Target: approximately {n_units} units.

Return a JSON array:
[
  {{
    "unit": "Unit Name",
    "topics": ["Topic 1", "Topic 2", "Topic 3", "Topic 4", "Topic 5"]
  }}
]

Rules:
- Progress logically from foundational to advanced.
- Each topic should be learnable in 1–2 study sessions.
- Unit names should be descriptive (e.g. "Functions & Scope" not "Unit 3").
- Cover the subject comprehensively — no major gaps.
- Return exactly {n_units} units.
"""
    try:
        result = generate_json(prompt, system_prompt=system)
        validated = _validate_and_repair(result, course)
        if len(validated) >= MIN_UNITS:
            return validated
    except Exception:
        pass
    return _fallback_syllabus(course)



def enrich_topics(
    syllabus: list[SyllabusUnit],
    course: str,
    unit_name: str,
) -> list[str]:
    """
    Expand a unit's topic list by asking llama3 to add sub-topics or
    missing important topics.

    Args:
        syllabus  : The full parsed syllabus (for context).
        course    : Course name.
        unit_name : Name of the unit to enrich.

    Returns:
        Enriched list of topic strings for that unit.
    """
    # Find the unit
    target = next((u for u in syllabus if u["unit"] == unit_name), None)
    if not target:
        return []

    existing_topics = target["topics"]
    all_units       = [u["unit"] for u in syllabus]

    system = (
        "You are an expert curriculum designer. "
        "Respond ONLY with valid JSON — no explanation, no markdown fences."
    )
    prompt = f"""
Course: "{course}"
Unit: "{unit_name}"
Existing topics in this unit: {existing_topics}
Other units in the course: {all_units}

Add 2–4 important topics that are missing from this unit but belong here.
Do NOT repeat existing topics. Do NOT add topics that belong in other units.

Return a JSON array of new topic name strings ONLY (not the full unit):
["New Topic 1", "New Topic 2", "New Topic 3"]
"""
    try:
        result = generate_json(prompt, system_prompt=system)
        if isinstance(result, list):
            new_topics = [str(t).strip() for t in result if isinstance(t, str) and t.strip()]
            # Merge, deduplicate
            combined = existing_topics + [
                t for t in new_topics
                if t.lower() not in {x.lower() for x in existing_topics}
            ]
            return combined[:MAX_TOPICS_UNIT]
    except Exception:
        pass
    return existing_topics


def add_learning_outcomes(syllabus: list[SyllabusUnit], course: str) -> list[dict]:
    """
    Add learning outcomes to each unit.
    Returns an enriched syllabus where each unit has a 'outcomes' field.

    Args:
        syllabus: Parsed syllabus.
        course  : Course name.

    Returns:
        List of dicts: {"unit": str, "topics": list, "outcomes": list[str]}
    """
    enriched = []
    for unit in syllabus:
        system = (
            "You are an expert curriculum designer. "
            "Respond ONLY with valid JSON — no explanation, no markdown fences."
        )
        prompt = f"""
Course: "{course}"
Unit: "{unit['unit']}"
Topics: {unit['topics']}

Write 2–3 clear learning outcomes for this unit.
Each outcome starts with an action verb (Understand, Apply, Analyse, etc.).

Return a JSON array of outcome strings:
["By the end of this unit, students will be able to...", ...]
"""
        try:
            outcomes = generate_json(prompt, system_prompt=system)
            if not isinstance(outcomes, list):
                outcomes = []
        except Exception:
            outcomes = []

        enriched.append({
            "unit":     unit["unit"],
            "topics":   unit["topics"],
            "outcomes": outcomes[:3],
        })

    return enriched



def parse_from_pdf(
    file_bytes: bytes,
    course: str,
) -> list[SyllabusUnit]:
    """
    Parse a syllabus from a PDF file.

    Args:
        file_bytes : Raw PDF bytes.
        course     : Course name for context.

    Returns:
        List of SyllabusUnit dicts, or fallback on failure.
    """
    raw_text = extract_text_from_pdf(file_bytes)
    if not raw_text.strip():
        return _fallback_syllabus(course)

    truncated = _truncate(raw_text)
    result    = _structure_with_ai(truncated, course)
    return result if result else _fallback_syllabus(course)


def parse_from_image(
    file_bytes: bytes,
    mime_type: str,
    course: str,
) -> list[SyllabusUnit]:
    """
    Parse a syllabus from an image (PNG, JPG, WEBP).

    Args:
        file_bytes : Raw image bytes.
        mime_type  : e.g. "image/png"
        course     : Course name.

    Returns:
        List of SyllabusUnit dicts, or fallback on failure.
    """
    raw_text = extract_text_from_image(file_bytes, mime_type)
    if not raw_text.strip():
        # Vision unavailable — generate from course name
        return _generate_from_name(course)

    truncated = _truncate(raw_text)
    result    = _structure_with_ai(truncated, course)
    return result if result else _generate_from_name(course)


def parse_from_text(
    raw_text: str,
    course: str,
) -> list[SyllabusUnit]:
    """
    Parse a syllabus from pasted plain text.

    Args:
        raw_text : Text pasted by the user.
        course   : Course name.

    Returns:
        List of SyllabusUnit dicts.
    """
    if not raw_text.strip():
        return _fallback_syllabus(course)

    cleaned   = _clean_text(raw_text)
    truncated = _truncate(cleaned)
    result    = _structure_with_ai(truncated, course)
    return result if result else _fallback_syllabus(course)


def parse_from_url(
    url: str,
    course: str,
) -> list[SyllabusUnit]:
    """
    Fetch a syllabus from a URL (e.g. course page, university site) and parse it.

    Args:
        url    : Page URL.
        course : Course name.

    Returns:
        List of SyllabusUnit dicts.
    """
    raw_text = fetch_text_from_url(url)
    if not raw_text.strip():
        return _fallback_syllabus(course)

    truncated = _truncate(raw_text)
    result    = _structure_with_ai(truncated, course)
    return result if result else _fallback_syllabus(course)


def generate_from_course_name(
    course: str,
    depth: str = "standard",
    n_units: int = 7,
) -> list[SyllabusUnit]:
    """
    Generate a complete syllabus from just the course name using llama3.

    Args:
        course  : Course or subject name.
        depth   : "beginner" | "standard" | "advanced"
        n_units : Approximate number of units to generate.

    Returns:
        List of SyllabusUnit dicts.
    """
    return _generate_from_name(course, depth=depth, n_units=n_units)


def parse(
    source: str | bytes,
    course: str,
    source_type: SourceType = "auto",
    mime_type: str = "image/jpeg",
    depth: str = "standard",
    n_units: int = 7,
) -> list[SyllabusUnit]:
    """
    Unified parse entry point — auto-detects source type if not specified.

    Args:
        source      : bytes (PDF/image), str (text/URL), or "" (generate).
        course      : Course name.
        source_type : "pdf" | "image" | "text" | "url" | "auto"
        mime_type   : For image sources.
        depth       : For AI-generated syllabi.
        n_units     : For AI-generated syllabi.

    Returns:
        List of SyllabusUnit dicts.
    """
    # Auto-detect
    if source_type == "auto":
        if isinstance(source, bytes):
            # Peek at magic bytes to detect PDF
            if source[:4] == b"%PDF":
                source_type = "pdf"
            else:
                source_type = "image"
        elif isinstance(source, str):
            s = source.strip()
            if not s:
                source_type = "generate"
            elif s.startswith("http://") or s.startswith("https://"):
                source_type = "url"
            else:
                source_type = "text"
        else:
            source_type = "generate"

    if source_type == "pdf":
        return parse_from_pdf(source, course)
    elif source_type == "image":
        return parse_from_image(source, mime_type, course)
    elif source_type == "text":
        return parse_from_text(source, course)
    elif source_type == "url":
        return parse_from_url(source, course)
    else:
        return generate_from_course_name(course, depth=depth, n_units=n_units)



def to_json(syllabus: list[SyllabusUnit], indent: int = 2) -> str:
    """Serialise syllabus to a JSON string."""
    return json.dumps(syllabus, indent=indent, ensure_ascii=False)


def to_markdown(syllabus: list[SyllabusUnit], course: str = "") -> str:
    """
    Convert syllabus to a readable Markdown document.

    Returns:
        Markdown string.
    """
    lines = []
    if course:
        lines.append(f"# {course} — Syllabus\n")
    for i, unit in enumerate(syllabus, 1):
        lines.append(f"## Unit {i}: {unit['unit']}\n")
        for topic in unit["topics"]:
            lines.append(f"- {topic}")
        lines.append("")
    return "\n".join(lines)


def to_flat_topic_list(syllabus: list[SyllabusUnit]) -> list[dict]:
    """
    Flatten a nested syllabus into a flat ordered list of topic dicts.
    Used by the adaptive engine and learning path generator.

    Returns:
        List of {"unit": str, "topic": str, "mastery": 0, "status": "not_started"}
    """
    flat = []
    for unit in syllabus:
        for topic in unit["topics"]:
            flat.append({
                "unit":    unit["unit"],
                "topic":   topic,
                "mastery": 0,
                "status":  "not_started",
            })
    return flat


def get_all_topics(syllabus: list[SyllabusUnit]) -> list[str]:
    """Return a flat list of all topic name strings."""
    return [topic for unit in syllabus for topic in unit["topics"]]


def get_unit_for_topic(syllabus: list[SyllabusUnit], topic_name: str) -> str | None:
    """Return the unit name that contains a given topic, or None."""
    for unit in syllabus:
        if topic_name in unit["topics"]:
            return unit["unit"]
    return None


def count_topics(syllabus: list[SyllabusUnit]) -> int:
    """Return the total number of topics across all units."""
    return sum(len(u["topics"]) for u in syllabus)


def syllabus_summary(syllabus: list[SyllabusUnit], course: str = "") -> str:
    """
    Generate a one-paragraph human-readable summary of the syllabus
    using llama3.

    Returns:
        Summary string.
    """
    topic_list = get_all_topics(syllabus)
    prompt = (
        f"Summarise this course syllabus for '{course}' in 2–3 sentences. "
        f"Mention the number of units ({len(syllabus)}), the total topics ({len(topic_list)}), "
        f"and the key areas covered: {', '.join(topic_list[:12])}. "
        f"Be concise and informative. Output only the summary paragraph."
    )
    try:
        return generate(prompt).strip()
    except Exception:
        total = count_topics(syllabus)
        return (
            f"This syllabus covers {len(syllabus)} units and {total} topics "
            f"across {course}. "
            f"Key areas include: {', '.join(topic_list[:5])}."
        )