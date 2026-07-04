"""
ai_service.py
-------------
Handles all communication with the Gemini API.

Responsibilities:
1. Send the ticket description to Gemini using the prompt from prompts.py.
2. Clean up Gemini's raw text response (it sometimes wraps JSON in ```json fences
   even when told not to — we defensively strip that).
3. Parse the JSON and validate it against AIAnalysisResult (schemas.py).
4. Raise a clear exception if anything goes wrong, so routes.py can return
   a proper HTTP error instead of crashing.
"""

import json

import google.generativeai as genai
from pydantic import ValidationError

from app.config import settings
from app.prompts import build_analysis_prompt, build_reply_prompt
from app.schemas import AIAnalysisResult, ReplyDraftResponse

# Configure the Gemini SDK once, using the key loaded from .env via config.py
genai.configure(api_key=settings.GEMINI_API_KEY)


class AIServiceError(Exception):
    """Custom exception so routes.py can catch AI-specific failures
    separately from generic errors, and return a meaningful HTTP response."""
    pass


def _clean_json_text(raw_text: str) -> str:
    """
    Gemini sometimes returns JSON wrapped in markdown code fences like:
        ```json
        { ... }
        ```
    even when explicitly told not to. This strips those fences so
    json.loads() doesn't fail.
    """
    text = raw_text.strip()
    if text.startswith("```"):
        # Remove the opening fence (```json or ```) and closing fence (```)
        text = text.strip("`")
        text = text.replace("json", "", 1).strip() if text.lower().startswith("json") else text
    return text.strip()


def analyze_ticket(description: str) -> AIAnalysisResult:
    """
    Main entry point called by routes.py.

    Flow:
    1. Build the prompt with the ticket description injected in.
    2. Call Gemini's generate_content().
    3. Clean + parse the JSON text response.
    4. Validate it against AIAnalysisResult — if Gemini returned something
       malformed or missing a field, this raises a clear ValidationError
       which we catch and re-raise as our own AIServiceError.
    """
    model = genai.GenerativeModel(settings.GEMINI_MODEL)
    prompt = build_analysis_prompt(description)

    try:
        response = model.generate_content(prompt)
        raw_text = response.text
    except Exception as e:
        raise AIServiceError(f"Gemini API call failed: {e}")

    cleaned_text = _clean_json_text(raw_text)

    try:
        parsed_json = json.loads(cleaned_text)
    except json.JSONDecodeError as e:
        raise AIServiceError(f"Gemini returned invalid JSON: {e}. Raw response: {raw_text}")

    try:
        return AIAnalysisResult(**parsed_json)
    except ValidationError as e:
        raise AIServiceError(f"Gemini JSON did not match expected schema: {e}")


def draft_reply(subject: str, description: str, summary: str, suggested_solution: str) -> ReplyDraftResponse:
    """
    Generates a customer-facing reply draft for the admin to review/edit.
    Same defensive pattern as analyze_ticket(): clean the response, parse
    JSON, validate against a strict schema before trusting it.
    """
    model = genai.GenerativeModel(settings.GEMINI_MODEL)
    prompt = build_reply_prompt(subject, description, summary, suggested_solution)

    try:
        response = model.generate_content(prompt)
        raw_text = response.text
    except Exception as e:
        raise AIServiceError(f"Gemini API call failed: {e}")

    cleaned_text = _clean_json_text(raw_text)

    try:
        parsed_json = json.loads(cleaned_text)
    except json.JSONDecodeError as e:
        raise AIServiceError(f"Gemini returned invalid JSON: {e}. Raw response: {raw_text}")

    try:
        return ReplyDraftResponse(**parsed_json)
    except ValidationError as e:
        raise AIServiceError(f"Gemini JSON did not match expected schema: {e}")
