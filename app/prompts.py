"""
prompts.py
----------
Keeps the AI prompt text separate from the API-calling logic (ai_service.py).
This is "prompt engineering as a first-class citizen" — easy to tweak wording
without touching code logic, and easy to point to in an interview as a
deliberate design choice (separation of concerns again).
"""

ANALYSIS_PROMPT_TEMPLATE = """You are an intelligent customer support assistant.
Analyze the following customer support ticket description.

Ticket Description:
\"\"\"{description}\"\"\"

Return ONLY valid JSON with exactly these fields, no markdown, no explanations, no code fences:
{{
  "category": "one of: Billing, Technical, Account, General",
  "priority": "one of: Low, Medium, High",
  "sentiment": "one of: Positive, Neutral, Negative",
  "summary": "a one-sentence summary of the issue",
  "suggested_solution": "a short, actionable solution the customer or support team can try"
}}

Rules:
- Output must be raw JSON only. Do not wrap it in ```json or any other formatting.
- Do not add any text before or after the JSON object.
"""


def build_analysis_prompt(description: str) -> str:
    """Fills the template with the actual ticket description."""
    return ANALYSIS_PROMPT_TEMPLATE.format(description=description)