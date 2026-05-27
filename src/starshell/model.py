"""Shared LLM model configuration."""

import json
import os

from agents import ModelSettings, set_tracing_disabled
from agents.extensions.models.litellm_model import LitellmModel
from agents.model_settings import Reasoning

from .config import dotenv

# ---------------------------------------------------------------------------
# Monkey-patch litellm to allow reasoning_effort="xhigh" for all GPT-5 models
# on Azure.  litellm 1.81 only allows xhigh for gpt-5.1-codex-max and gpt-5.2;
# Azure actually supports it for gpt-5.4 as well.
# ---------------------------------------------------------------------------
from litellm.llms.openai.chat.gpt_5_transformation import OpenAIGPT5Config

_orig_map_openai_params = OpenAIGPT5Config.map_openai_params


def _patched_map_openai_params(self, non_default_params, optional_params, model, drop_params):
    """Allow xhigh reasoning_effort for any GPT-5 model."""
    # Temporarily pretend the model is gpt-5.2 so the xhigh check passes
    reasoning_effort = (
        non_default_params.get("reasoning_effort")
        or optional_params.get("reasoning_effort")
    )
    spoofed_model = model
    if reasoning_effort == "xhigh" and "gpt-5" in model:
        spoofed_model = "gpt-5.2"
    return _orig_map_openai_params(self, non_default_params, optional_params, spoofed_model, drop_params)


OpenAIGPT5Config.map_openai_params = _patched_map_openai_params

# Also patch the Azure subclass which delegates to the OpenAI one
try:
    from litellm.llms.azure.chat.gpt_5_transformation import AzureOpenAIGPT5Config
    AzureOpenAIGPT5Config.map_openai_params = _patched_map_openai_params
except ImportError:
    pass

# ---------------------------------------------------------------------------
# Global retry config: every LLM call (inside an agent turn) retries up to 5
# times on transient errors (429 rate limits, 5xx, connection resets) with
# exponential backoff. Prevents a single rate-limit blip from killing a task.
# ---------------------------------------------------------------------------
import litellm

litellm.num_retries = 5
litellm.request_timeout = 120

# ---------------------------------------------------------------------------

DEFAULT_MODEL_ID = "bedrock/us.anthropic.claude-opus-4-6-v1"


def _resolve_model_id(model_id: str | None = None) -> str:
    """Resolve the effective model ID from explicit arg, env var, or default."""
    return model_id or dotenv.get("LITELLM_MODEL", DEFAULT_MODEL_ID)


def _is_openrouter_model(model_id: str) -> bool:
    return model_id.startswith("openrouter/")


# Per-model OpenRouter provider-routing chain. Empirical reliability (May 2026):
# Parasail's bf16 endpoint is heavily per-key rate-limited (~3% success on burst);
# Novita's bf16 is the most reliable full-precision option (~85%); SiliconFlow
# and DeepInfra fp8 are a quality step down but rarely throttle.
_OPENROUTER_PROVIDER_CHAINS: dict[str, list[str]] = {
    "openrouter/google/gemma-4-31b-it": [
        "novita/bf16",
        "siliconflow/fp8",
        "deepinfra/fp8",
    ],
    "openrouter/qwen/qwen3.6-27b": [
        # No bf16 providers; all fp8 or unknown. Burst-tested order: 100%
        # success at p90 < 2s, skipping wandb (expensive), chutes (p90 17s),
        # deepinfra (currently down), venice (5/20).
        "siliconflow/fp8",
        "morph",
        "ambient",
    ],
}


def _is_vertex_model(model_id: str) -> bool:
    return model_id.startswith("vertex_ai/")


def _get_vertex_credentials() -> str | None:
    """Load Vertex AI credentials JSON from GOOGLE_APPLICATION_CREDENTIALS."""
    creds_path = dotenv.get("GOOGLE_APPLICATION_CREDENTIALS", "")
    if creds_path and os.path.exists(creds_path):
        with open(creds_path) as f:
            return json.dumps(json.load(f))
    return None


def _hosted_vllm_base_url(model_id: str) -> str | None:
    """Look up a per-model base URL from HOSTED_VLLM_ENDPOINTS (JSON map).

    For ``hosted_vllm/<model>``, return the URL from a JSON map env var like
    ``HOSTED_VLLM_ENDPOINTS={"gemma4-31B-it": "https://...", ...}``. Falls
    through to None if no map is set or the model isn't listed; litellm then
    falls back to its native ``HOSTED_VLLM_API_BASE`` env var (single-endpoint).
    """
    if not model_id.startswith("hosted_vllm/"):
        return None
    raw = dotenv.get("HOSTED_VLLM_ENDPOINTS", "").strip().strip("'\"")
    if not raw:
        return None
    try:
        endpoints = json.loads(raw)
    except json.JSONDecodeError:
        return None
    model_name = model_id.split("/", 1)[1]
    return endpoints.get(model_name)


def get_model(model_id: str | None = None) -> LitellmModel:
    """Return a LitellmModel for the given *model_id*.

    Resolution order: explicit *model_id* > ``LITELLM_MODEL`` env var > default.
    """
    resolved = _resolve_model_id(model_id)
    base_url = _hosted_vllm_base_url(resolved)
    if base_url:
        return LitellmModel(model=resolved, base_url=base_url)
    return LitellmModel(model=resolved)


def get_model_settings(model_id: str | None = None) -> ModelSettings:
    """Return ModelSettings tailored for the resolved model."""
    resolved = _resolve_model_id(model_id)
    if "gpt" in resolved:
        return ModelSettings(reasoning=Reasoning(effort="medium"))
    if _is_vertex_model(resolved):
        # Vertex AI (e.g. vertex_ai/gemini-3.5-flash). Pass credentials JSON
        # and project/location explicitly so litellm doesn't need to rely on
        # ambient gcloud auth.
        extra_body: dict = {}
        creds = _get_vertex_credentials()
        if creds:
            extra_body["vertex_credentials"] = creds
        vertex_project = dotenv.get("VERTEXAI_PROJECT", "")
        vertex_location = dotenv.get("VERTEXAI_LOCATION", "global")
        if vertex_project:
            extra_body["vertex_project"] = vertex_project
        if vertex_location:
            extra_body["vertex_location"] = vertex_location
        return ModelSettings(
            reasoning=Reasoning(effort="medium"),
            extra_body=extra_body if extra_body else None,
        )
    if _is_openrouter_model(resolved):
        # Open-weight models (gemma-4, qwen3.6, …) routed through OpenRouter.
        # No reasoning_effort — these models don't expose one — and drop any
        # unknown params so litellm doesn't choke on models missing from its registry.
        extra: dict = {"drop_params": True}
        chain = _OPENROUTER_PROVIDER_CHAINS.get(resolved)
        if chain:
            # Pin provider order to prefer full-precision (bf16) over quantized.
            # allow_fallbacks=True so rate-limited providers fail over instead of crashing.
            extra["provider"] = {"order": chain, "allow_fallbacks": True}
        return ModelSettings(extra_body=extra)
    return ModelSettings()


# Backward-compatible default instance.
model = get_model()

set_tracing_disabled(True)
