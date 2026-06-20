"""Shared Gemini helpers for Nell and Finn modules."""

import json
import os
import re
from pathlib import Path
from typing import Any, Dict, Optional

from dotenv import load_dotenv

_ENV_LOADED = False


def _ensure_env() -> None:
    global _ENV_LOADED
    if _ENV_LOADED:
        return
    root = Path(__file__).resolve().parent.parent
    load_dotenv(root / ".env")
    load_dotenv()
    _ENV_LOADED = True


def get_gemini_model(model_name: str = "gemini-2.5-flash"):
    _ensure_env()
    import google.generativeai as genai

    key = os.getenv("GEMINI_API_KEY")
    if not key:
        raise ValueError("Missing GEMINI_API_KEY in environment.")
    genai.configure(api_key=key)
    return genai.GenerativeModel(model_name)


def parse_json_response(text: str) -> Dict[str, Any]:
    text = text.strip()
    if text.startswith("```"):
        parts = text.split("```")
        if len(parts) >= 3:
            text = parts[1].strip()
            if text.lower().startswith("json"):
                text = text[4:].strip()
    return json.loads(text)


def generate_json(
    user_prompt: str,
    *,
    system: str = "",
    model_name: str = "gemini-2.5-flash",
) -> Dict[str, Any]:
    model = get_gemini_model(model_name)
    full = f"{system}\n\n{user_prompt}" if system else user_prompt
    response = model.generate_content(full)
    return parse_json_response(response.text)


def generate_text(
    user_prompt: str,
    *,
    system: str = "",
    model_name: str = "gemini-2.5-flash",
) -> str:
    model = get_gemini_model(model_name)
    full = f"{system}\n\n{user_prompt}" if system else user_prompt
    response = model.generate_content(full)
    return response.text.strip()
