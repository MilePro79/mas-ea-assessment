"""Model clients. The provider is chosen in the run configuration (provider: ...).

Every client offers the same two methods, so the run does not depend on the
provider and tests can use a fake client without network:

- unsupported_options(options) -> list of option names the client cannot send
- generate(prompt, options, timeout_seconds) -> dict with text, model_version,
  response_id, finish_reason, tokens (errors are raised, e.g. TimeoutError)

Only Gemini is built in (stage E4). Other providers follow later.
"""

import asyncio

from agent_framework import Agent
from agent_framework.gemini import GeminiChatClient
from google.genai import types

PROVIDERS = ["gemini"]


def make_client(config):
    """Return the client for config['provider']. Unknown provider -> ValueError."""
    provider = config["provider"]
    if provider == "gemini":
        return GeminiClient(config["model"])
    raise ValueError(
        f"Unbekannter provider: {provider!r}. Unterstützt: {', '.join(PROVIDERS)}"
    )


class GeminiClient:
    provider = "gemini"

    def __init__(self, model):
        self.model = model

    def unsupported_options(self, options):
        """Options the installed google-genai cannot forward to Gemini."""
        fields = types.GenerateContentConfig.model_fields
        return [name for name in ["temperature", "seed"] if name in options and name not in fields]

    async def _run(self, prompt, options):
        agent = Agent(client=GeminiChatClient(model=self.model))
        return await agent.run(prompt, options=options)

    def generate(self, prompt, options, timeout_seconds):
        """One call. The package has no timeout parameter, so asyncio.wait_for is used."""
        response = asyncio.run(asyncio.wait_for(self._run(prompt, options), timeout_seconds))
        gemini_response = find_gemini_response(response)
        return {
            "text": response.text,
            "model_version": gemini_response.model_version if gemini_response else None,
            "response_id": gemini_response.response_id if gemini_response else None,
            "finish_reason": str(response.finish_reason) if response.finish_reason else None,
            "tokens": token_counts(gemini_response),
        }


def find_gemini_response(response):
    """Follow raw_representation down to Gemini's own GenerateContentResponse."""
    current = response
    for _ in range(5):
        if isinstance(current, types.GenerateContentResponse):
            return current
        current = getattr(current, "raw_representation", None)
    return None


def token_counts(gemini_response):
    """Token counts as reported by the API (None if not reported)."""
    usage = gemini_response.usage_metadata if gemini_response else None
    if usage is None:
        return None
    return {
        "input": usage.prompt_token_count,
        "output": usage.candidates_token_count,  # without thinking tokens
        "reasoning": usage.thoughts_token_count,
        "cached": usage.cached_content_token_count,  # part of input
        "total": usage.total_token_count,
    }
