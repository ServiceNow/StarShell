"""StarShell — a ServiceNow assistant built on the OpenAI Agents SDK."""

import os

# Must be set before any `from agents import ...` anywhere in the package.
os.environ["OPENAI_AGENTS_ENABLE_LITELLM_SERIALIZER_PATCH"] = "true"
