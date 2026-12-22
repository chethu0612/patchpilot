import os

from google import genai

MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

PROMPT = """You are PatchPilot Copilot, an assistant for Linux patch operations.
A patch run was halted. Using ONLY the data below, explain in simple English:
1. What went wrong (2-3 sentences).
2. The most likely cause.
3. Safe next steps for a human operator (at most 3 bullet points).
Do not invent facts. If the data is not enough, say what is missing.
You only advise. You never run commands.

DATA:
{data}
"""


def explain_run(data: str) -> str:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        return "Copilot is not configured: GEMINI_API_KEY is missing."

    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(
        model=MODEL,
        contents=PROMPT.format(data=data),
    )
    return response.text