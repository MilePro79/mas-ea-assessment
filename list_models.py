"""List the Gemini Flash models available with the API key in .env.

Purpose: find the exact model name for GOOGLE_MODEL (setup step S32).
The API key itself is never printed.
"""

import os

from dotenv import load_dotenv
from google import genai

load_dotenv()  # reads GOOGLE_API_KEY from .env

client = genai.Client(api_key=os.environ["GOOGLE_API_KEY"])

print("Available Flash models (usable for text generation):")
for model in client.models.list():
    actions = model.supported_actions or []
    if "flash" in model.name and "generateContent" in actions:
        print(f"  {model.name:<45} {model.display_name}")
