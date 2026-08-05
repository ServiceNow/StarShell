"""Smoke tests for LiteLLM model connectivity.

Usage:  pytest tests/test_litellm.py -v
"""

import os
from pathlib import Path

import pytest
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent.parent / ".env")

import litellm


def _chat(model: str, api_base: str | None = None) -> str:
    kwargs = {"api_base": api_base} if api_base else {}
    resp = litellm.completion(
        model=model,
        messages=[{"role": "user", "content": "What is the capital of France?"}],
        **kwargs,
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
def test_vertex_gemini_3_1_pro():
    _chat("vertex_ai/gemini-3.1-pro-preview")


@pytest.mark.skipif(
    not os.environ.get("GOOGLE_APPLICATION_CREDENTIALS"),
    reason="GOOGLE_APPLICATION_CREDENTIALS not set",
)
def test_vertex_gemini_3_5_flash():
    _chat("vertex_ai/gemini-3.5-flash")


@pytest.mark.skipif(
    not os.environ.get("OPENROUTER_API_KEY"),
    reason="OPENROUTER_API_KEY not set",
)
def test_openrouter_gemma_4_31b_it():
    _chat("openrouter/google/gemma-4-31b-it")


@pytest.mark.skipif(
    not os.environ.get("OPENROUTER_API_KEY"),
    reason="OPENROUTER_API_KEY not set",
)
def test_openrouter_qwen3_6_27b():
    _chat("openrouter/qwen/qwen3.6-27b")


@pytest.mark.skipif(
    not (os.environ.get("HOSTED_VLLM_ENDPOINTS") or os.environ.get("HOSTED_VLLM_API_BASE")),
    reason="HOSTED_VLLM_ENDPOINTS / HOSTED_VLLM_API_BASE not set",
)
def test_hosted_vllm():
    # Iterates every model in HOSTED_VLLM_ENDPOINTS so adding a new endpoint
    # to .env automatically extends test coverage. Falls back to
    # HOSTED_VLLM_MODEL (or 'gemma-4-31B-it') for single-endpoint setups.
    import json

    raw = os.environ.get("HOSTED_VLLM_ENDPOINTS", "").strip().strip("'\"")
    if raw:
        endpoints = json.loads(raw)
        assert endpoints, "HOSTED_VLLM_ENDPOINTS is empty"
        for model_name, api_base in endpoints.items():
            _chat(f"hosted_vllm/{model_name}", api_base=api_base)
    else:
        model_name = os.environ.get("HOSTED_VLLM_MODEL", "gemma-4-31B-it")
        _chat(f"hosted_vllm/{model_name}")
