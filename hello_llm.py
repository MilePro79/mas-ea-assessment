"""First call of a language model via the Microsoft Agent Framework (setup step S34).

Reads GOOGLE_API_KEY and GOOGLE_MODEL from .env and asks the model for a short greeting.
Only a test sentence is sent - no data from the thesis.
"""

import asyncio
import os
import time

print("1/4 Skript gestartet, lade Pakete ...", flush=True)

from dotenv import load_dotenv
from agent_framework import Agent
from agent_framework.gemini import GeminiChatClient

load_dotenv()  # reads GOOGLE_API_KEY and GOOGLE_MODEL from .env
print("2/4 Pakete geladen. Modell laut .env:", os.environ.get("GOOGLE_MODEL"), flush=True)
print("    Schlüssel vorhanden:", bool(os.environ.get("GOOGLE_API_KEY")), flush=True)

TIMEOUT_SECONDS = 60


async def main() -> None:
    agent = Agent(
        client=GeminiChatClient(),
        instructions="Antworte kurz auf Deutsch in Schweizer Schreibweise.",
    )
    print(f"3/4 Sende Anfrage an Gemini (max. {TIMEOUT_SECONDS} s) ...", flush=True)
    start = time.time()
    try:
        response = await asyncio.wait_for(
            agent.run("Sag Hallo und nenne in einem Satz, welches Modell du bist."),
            timeout=TIMEOUT_SECONDS,
        )
    except asyncio.TimeoutError:
        print(f"FEHLER: keine Antwort nach {TIMEOUT_SECONDS} s.", flush=True)
        return
    except Exception as error:  # show any error in plain form
        print("FEHLER:", type(error).__name__, "-", error, flush=True)
        return

    print(f"4/4 Antwort nach {time.time() - start:.1f} s erhalten.", flush=True)
    print("Antwort:", response.text)
    print("Token-Verbrauch:", response.usage_details)


asyncio.run(main())
