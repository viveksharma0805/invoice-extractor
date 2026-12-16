"""
The four models we compare: a small and a large one from each provider.

Prices are USD per 1 million tokens. They change, so each one has the date it
was checked. Cost per invoice = tokens used x price, printed after every run.
"""

MODELS = {
    "claude-small": {
        "provider": "anthropic",
        "model": "claude-haiku-5-5",
        "usd_per_m_input": 0.10,   # checked 2026-12-14
        "usd_per_m_output": 0.50,
    },
    "claude-large": {
        "provider": "anthropic",
        "model": "claude-opus-5-5",
        "usd_per_m_input": 4.00,   # checked 2026-12-14
        "usd_per_m_output": 20.00,
    },
    "openai-small": {
        "provider": "openai",
        "model": "gpt-6-luna",     # worked in Phase 0 (hello-ai-apis)
        "usd_per_m_input": None,   # TODO vivek: fill in from OpenAI's pricing page
        "usd_per_m_output": None,
    },
    "openai-large": {
        "provider": "openai",
        "model": "gpt-6.3-astra",  # TODO vivek: confirm the exact ID on OpenAI's models page
        "usd_per_m_input": None,
        "usd_per_m_output": None,
    },
}


def cost_usd(model_key: str, input_tokens: int, output_tokens: int):
    m = MODELS.get(model_key)
    if m is None or m["usd_per_m_input"] is None or m["usd_per_m_output"] is None:
        return None
    return (input_tokens * m["usd_per_m_input"] + output_tokens * m["usd_per_m_output"]) / 1_000_000
