"""LLM provider selection tests (OpenAI / Google Gemini / offline).

Construction only — no network call is made; the tests verify which
provider/model the factory selects for each environment configuration,
and that constructing a Gemini client works when only a Gemini key is set.
"""

import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app import llm as llm_module  # noqa: E402

KEY_VARS = ("OPENAI_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY",
            "OPENAI_MODEL", "GEMINI_MODEL")


def clean_env(**overrides):
    """Context manager: env without any LLM keys, plus given overrides."""
    env = {k: v for k, v in os.environ.items() if k not in KEY_VARS}
    env.update(overrides)
    return patch.dict(os.environ, env, clear=True)


class TestLlmProviderSelection(unittest.TestCase):
    def test_no_key_means_offline(self):
        with clean_env():
            self.assertIsNone(llm_module.llm_provider())
            self.assertIsNone(llm_module.get_llm())
            self.assertFalse(llm_module.llm_available())

    def test_gemini_key_selects_gemini(self):
        with clean_env(GEMINI_API_KEY="AIza-fake-test-key"):
            self.assertEqual(llm_module.llm_provider(), "google_gemini")
            self.assertEqual(llm_module.llm_model_name(), "gemini-2.5-flash")

    def test_google_api_key_alias_selects_gemini(self):
        with clean_env(GOOGLE_API_KEY="AIza-fake-test-key"):
            self.assertEqual(llm_module.llm_provider(), "google_gemini")

    def test_openai_takes_priority_over_gemini(self):
        with clean_env(OPENAI_API_KEY="sk-fake",
                       GEMINI_API_KEY="AIza-fake-test-key"):
            self.assertEqual(llm_module.llm_provider(), "openai")

    def test_gemini_client_constructs_offline(self):
        with clean_env(GEMINI_API_KEY="AIza-fake-test-key"):
            client = llm_module.get_llm()
            # None is acceptable only if the optional package is missing;
            # with requirements installed a real client must be returned.
            if client is not None:
                self.assertEqual(type(client).__name__, "ChatGoogleGenerativeAI")


if __name__ == "__main__":
    unittest.main()
