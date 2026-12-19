"""Optional LLM factory with a safe offline fallback.

If ``OPENAI_API_KEY`` is set, a ChatOpenAI model is returned and the agents
use LLM reasoning (supervisor routing, prose polish). Otherwise ``None`` is
returned and every agent falls back to deterministic rule-based behaviour
that produces the same structure, routing and report outline. This keeps
the system runnable, reproducible and testable in a classroom while still
being a genuine LLM multi-agent system when a key is present.
"""

import os
from typing import Optional


def llm_provider() -> Optional[str]:
    """Return 'openai' when an OpenAI key is configured, else None."""
    return "openai" if os.getenv("OPENAI_API_KEY") else None


def llm_model_name() -> Optional[str]:
    """Return the active model name for display/health reporting."""
    return os.getenv("OPENAI_MODEL", "gpt-4o-mini") if llm_provider() else None


def get_llm():
    """Return a ChatOpenAI instance if configured, otherwise None."""
    if not os.getenv("OPENAI_API_KEY"):
        return None
    try:
        from langchain_openai import ChatOpenAI

        return ChatOpenAI(
            model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
            temperature=0.2,  # low temperature: factual/financial task, avoid creativity
        )
    except Exception:
        # Never crash the whole application because of the optional LLM.
        return None


def llm_available() -> bool:
    """Small helper used in logs/tests to report the active mode."""
    return bool(os.getenv("OPENAI_API_KEY"))
