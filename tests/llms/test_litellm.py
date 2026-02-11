"""Smoke tests for LiteLLM model connectivity.

Usage:  pytest tests/test_litellm.py -v
"""

import os
from pathlib import Path

import pytest
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent.parent / ".env")

import litellm


def _chat(model: str) -> str:
    resp = litellm.completion(
        model=model,
        messages=[{"role": "user", "content": "What is the capital of France?"}],
    )
    content = resp.choices[0].message.content
    assert content and len(content) > 0
    return content


@pytest.mark.skipif(
    not os.environ.get("AZURE_API_KEY"),
    reason="AZURE_API_KEY not set",
)
def test_azure_gpt():
    _chat("azure/gpt-5.4")


@pytest.mark.skipif(
    not os.environ.get("AWS_ACCESS_KEY_ID"),
    reason="AWS_ACCESS_KEY_ID not set",
)
def test_bedrock_claude_sonnet():
    _chat("bedrock/us.anthropic.claude-sonnet-4-6")


@pytest.mark.skipif(
    not os.environ.get("GOOGLE_APPLICATION_CREDENTIALS"),
    reason="GOOGLE_APPLICATION_CREDENTIALS not set",
)
def test_vertex_gemini():
    _chat("vertex_ai/gemini-3.1-pro-preview")
