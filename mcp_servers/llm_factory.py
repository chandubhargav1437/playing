"""
MedFlow AI - Shared LLM Factory
================================
Single place to control which LLM all MCP servers use.

Priority:
  1. Google Gemini  — if GOOGLE_API_KEY is set   (default in this project)
  2. OpenAI GPT-4o  — if OPENAI_API_KEY is set
  3. Raises clearly if neither key found

Set GEMINI_MODEL in .env to override the default model.
"""

import logging
import os

logger = logging.getLogger(__name__)

# ── Singleton ──────────────────────────────────────────────────────────────────
_llm = None


def get_llm():
    """
    Return a cached LangChain chat model instance.
    Prefers Google Gemini when GOOGLE_API_KEY is set, falls back to OpenAI.
    """
    global _llm
    if _llm is not None:
        return _llm

    google_key = os.getenv("GOOGLE_API_KEY")
    openai_key = os.getenv("OPENAI_API_KEY")

    if google_key:
        # ── Google Gemini ─────────────────────────────────────────────────────
        try:
            from langchain_google_genai import ChatGoogleGenerativeAI

            model_name = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")
            logger.info(f"[LLM] Using Google Gemini model: {model_name}")

            _llm = ChatGoogleGenerativeAI(
                model=model_name,
                google_api_key=google_key,
                temperature=0.1,
                # Retry logic for 429 quota errors
                max_retries=3,
            )
        except Exception as exc:
            logger.error(
                f"[LLM] Failed to initialise Google Gemini: "
                f"{type(exc).__name__}: {exc}"
            )
            raise

    elif openai_key:
        # ── OpenAI GPT-4o fallback ────────────────────────────────────────────
        try:
            from langchain_openai import ChatOpenAI

            logger.info("[LLM] Using OpenAI GPT-4o")
            _llm = ChatOpenAI(
                model="gpt-4o",
                temperature=0.1,
                api_key=openai_key,
            )
        except Exception as exc:
            logger.error(
                f"[LLM] Failed to initialise OpenAI: "
                f"{type(exc).__name__}: {exc}"
            )
            raise

    else:
        raise EnvironmentError(
            "No LLM API key found. Set GOOGLE_API_KEY (recommended) "
            "or OPENAI_API_KEY in your .env file."
        )

    return _llm


def call_llm(prompt: str) -> str:
    """
    Invoke the shared LLM with a prompt string and return the text content.
    Wraps the call in try/except — logs the full exception and re-raises
    so the orchestrator (or calling server) can handle failures explicitly.
    Never silently swallows errors.
    """
    try:
        llm = get_llm()
        response = llm.invoke(prompt)
        return response.content.strip()
    except Exception as exc:
        logger.error(
            f"[LLM] call_llm() failed: {type(exc).__name__}: {exc}"
        )
        raise


def reset_llm():
    """Force re-initialisation on next call (useful for tests)."""
    global _llm
    _llm = None
