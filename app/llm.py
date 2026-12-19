"""Optional LLM factory with safe offline fallback (OpenAI or Google Gemini).

Design choice:
    The assignment requires a LangGraph multi-agent system, usually built
    around an LLM. However, demonstrations and grading must not depend on
    having paid API keys or a network connection. Therefore:

      * If ``OPENAI_API_KEY`` is set          -> ChatOpenAI is used.
      * Else if ``GEMINI_API_KEY`` (or its alias ``GOOGLE_API_KEY``) is set
                                             -> ChatGoogleGenerativeAI
                                                (Google Gemini) is used.
      * Otherwise                            -> ``None`` is returned and
        every agent falls back to deterministic rule-based behaviour that
        produces the same structure, routing and report outline.

    Priority is OpenAI first, then Gemini. This keeps the system runnable,
    reproducible and testable in a classroom while still being a genuine
    LLM multi-agent system when any supported key is present. Model names
    are configurable: ``OPENAI_MODEL`` (default gpt-4o-mini) and
    ``GEMINI_MODEL`` (default gemini-2.5-flash).
"""

import os
from typing import Optional


def gemini_api_key() -> Optional[str]:
    """Return the configured Gemini key (GEMINI_API_KEY or GOOGLE_API_KEY)."""
    return os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or None


def llm_provider() -> Optional[str]:
    """Return 'openai', 'google_gemini', or None when no LLM key is set."""
    if os.getenv("OPENAI_API_KEY"):
        return "openai"
    if gemini_api_key():
        return "google_gemini"
    return None


def llm_model_name() -> Optional[str]:
    """Return the active model name for display/health reporting."""
    provider = llm_provider()
    if provider == "openai":
        return os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    if provider == "google_gemini":
        return os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    return None


def get_llm():
    """Return a configured chat model (OpenAI preferred, else Gemini), or None."""
    provider = llm_provider()
    if provider is None:
        return None
    try:
        if provider == "openai":
            from langchain_openai import ChatOpenAI

            return ChatOpenAI(
                model=llm_model_name(),
                temperature=0.2,  # low temperature: factual/financial task
            )
        # Google Gemini branch
        from langchain_google_genai import ChatGoogleGenerativeAI

        # NOTE: gemini-2.5-flash uses fixed sampling defaults and ignores the
        # `temperature` parameter (it emits a UserWarning if we pass one), so
        # we deliberately do not pass it here.
        return ChatGoogleGenerativeAI(
            model=llm_model_name(),
            google_api_key=gemini_api_key(),
        )
    except Exception:
        # Never crash the whole application because of the optional LLM
        # (missing package, bad key format, ...): fall back to offline mode.
        return None


def llm_available() -> bool:
    """Small helper used in logs/health endpoints to report the active mode."""
    return llm_provider() is not None
