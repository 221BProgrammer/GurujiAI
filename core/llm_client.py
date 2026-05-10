"""
GuruAI - LLM Client
Handles all communication with the local Ollama server (llama3).
"""

import requests
import json
from typing import Generator

OLLAMA_BASE_URL = "http://localhost:11434"
MODEL = "llama3"


def _post(endpoint: str, payload: dict) -> requests.Response:
    """Internal helper to POST to Ollama."""
    url = f"{OLLAMA_BASE_URL}{endpoint}"
    response = requests.post(url, json=payload, timeout=300)
    response.raise_for_status()
    return response


def is_ollama_running() -> bool:
    """Check if Ollama server is reachable."""
    try:
        r = requests.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=5)
        return r.status_code == 200
    except requests.exceptions.ConnectionError:
        return False


def is_model_available() -> bool:
    """Check if llama3 is pulled and ready."""
    try:
        r = requests.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=5)
        models = [m["name"] for m in r.json().get("models", [])]
        return any(MODEL in m for m in models)
    except Exception:
        return False


def chat(messages: list[dict], system_prompt: str = "") -> str:
    """
    Send a chat request to Ollama and return the full response as a string.

    Args:
        messages: List of {"role": "user"/"assistant", "content": "..."} dicts
        system_prompt: Optional system-level instruction

    Returns:
        Assistant response string
    """
    payload = {
        "model": MODEL,
        "messages": messages,
        "stream": False,
        "options": {
            "temperature": 0.7,
            "top_p": 0.9,
        },
    }
    if system_prompt:
        payload["messages"] = [{"role": "system", "content": system_prompt}] + messages

    response = _post("/api/chat", payload)
    return response.json()["message"]["content"]


def chat_stream(messages: list[dict], system_prompt: str = "") -> Generator[str, None, None]:
    """
    Stream a chat response from Ollama token by token.
    Use with Streamlit's st.write_stream().

    Args:
        messages: List of {"role": "user"/"assistant", "content": "..."} dicts
        system_prompt: Optional system-level instruction

    Yields:
        String tokens as they arrive
    """
    payload = {
        "model": MODEL,
        "messages": messages,
        "stream": True,
        "options": {
            "temperature": 0.7,
            "top_p": 0.9,
        },
    }
    if system_prompt:
        payload["messages"] = [{"role": "system", "content": system_prompt}] + messages

    with requests.post(
        f"{OLLAMA_BASE_URL}/api/chat",
        json=payload,
        stream=True,
        timeout=300,
    ) as r:
        r.raise_for_status()
        for line in r.iter_lines():
            if line:
                chunk = json.loads(line)
                token = chunk.get("message", {}).get("content", "")
                if token:
                    yield token
                if chunk.get("done"):
                    break


def generate(prompt: str, system_prompt: str = "") -> str:
    """
    Single-turn generation (no chat history). Useful for
    structured outputs like JSON question banks or syllabi.

    Args:
        prompt: The user prompt
        system_prompt: Optional system instruction

    Returns:
        Raw text response
    """
    payload = {
        "model": MODEL,
        "prompt": prompt,
        "stream": False,
        "system": system_prompt,
        "options": {
            "temperature": 0.4,   # lower = more deterministic for structured output
            "top_p": 0.9,
            "num_ctx": 4096,      # ensure enough context for full JSON responses
        },
    }
    response = _post("/api/generate", payload)
    return response.json()["response"]


def generate_json(prompt: str, system_prompt: str = "") -> dict | list:
    """
    Generate a response and parse it as JSON.
    Automatically strips markdown fences if present.

    Args:
        prompt: The user prompt (should instruct model to respond in JSON)
        system_prompt: Should reinforce JSON-only output

    Returns:
        Parsed Python dict or list

    Raises:
        ValueError: If response cannot be parsed as JSON
    """
    full_system = (
        (system_prompt + "\n\n" if system_prompt else "")
        + "IMPORTANT: Respond ONLY with valid JSON. No explanation, no markdown fences, no preamble."
    )
    raw = generate(prompt, system_prompt=full_system)

    # Strip markdown code fences if model ignores instructions
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("```")[1]
        if cleaned.startswith("json"):
            cleaned = cleaned[4:]
        cleaned = cleaned.strip()

    try:
        return json.loads(cleaned)
    except json.JSONDecodeError as e:
        raise ValueError(f"Model did not return valid JSON.\nRaw response:\n{raw}\nError: {e}")