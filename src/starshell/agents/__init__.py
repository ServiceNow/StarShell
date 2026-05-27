"""Agent helpers and type aliases."""

from __future__ import annotations

from typing import Any, Callable, Coroutine, Dict, List, Tuple

import logging

from agents import Agent, RunErrorHandlerResult, Runner
from agents.mcp import MCPServer

log = logging.getLogger(__name__)

# Type alias for the run_agent callable yielded by eval factories.
# Returns (normalized_messages, raw_trace, system_prompt, usage_dict).
RunAgentFn = Callable[
    [str, Dict[str, Any]],
    Coroutine[Any, Any, Tuple[List[Dict[str, str]], list, str, Dict[str, Any]]],
]

# ---------------------------------------------------------------------------
# Tool-output truncation
# ---------------------------------------------------------------------------

DEFAULT_MAX_CHARS = 10_000


def truncate_output(text: str, max_chars: int = DEFAULT_MAX_CHARS) -> str:
    """Truncate *text* to *max_chars*, appending a notice when trimmed."""
    if len(text) <= max_chars:
        return text
    return (
        text[:max_chars]
        + f"\n\n[OUTPUT TRUNCATED — showing first {max_chars:,} of {len(text):,} chars. "
        "Use filters or field selection to reduce response size.]"
    )


class TruncatingMCPServer(MCPServer):
    """Delegates to a real MCPServer but truncates text in call_tool results."""

    def __init__(self, server: MCPServer, max_chars: int = DEFAULT_MAX_CHARS):
        super().__init__()
        self._server = server
        self._max_chars = max_chars

    # -- delegated abstract methods / properties --

    @property
    def name(self) -> str:
        return self._server.name

    async def connect(self) -> None:
        await self._server.connect()

    async def cleanup(self) -> None:
        await self._server.cleanup()

    async def list_tools(self, run_context=None, agent=None):
        return await self._server.list_tools(run_context=run_context, agent=agent)

    async def list_prompts(self):
        return await self._server.list_prompts()

    async def get_prompt(self, name, arguments=None):
        return await self._server.get_prompt(name, arguments)

    @property
    def cached_tools(self):
        return self._server.cached_tools

    # -- truncating override --

    async def call_tool(self, tool_name, arguments=None, meta=None):
        result = await self._server.call_tool(tool_name, arguments, meta=meta)
        for block in result.content:
            if hasattr(block, "text") and isinstance(block.text, str):
                block.text = truncate_output(block.text, self._max_chars)
        return result


def normalize_messages(raw_messages: list) -> List[Dict[str, str]]:
    """Convert Runner output messages to simple {"role": str, "content": str} dicts.

    The OpenAI Agents SDK returns content as lists of content blocks
    (e.g. [{"type": "text", "text": "..."}]).  Validators expect plain strings.
    """
    normalized = []
    for msg in raw_messages:
        role = msg.get("role", "")
        content = msg.get("content", "")
        if isinstance(content, list):
            # Concatenate text parts, skip non-text blocks (tool_use, etc.)
            content = "\n".join(
                part.get("text", "") for part in content
                if isinstance(part, dict) and part.get("type") in ("text", "output_text")
            )
        if role in ("user", "assistant") and content:
            normalized.append({"role": role, "content": content})
    return normalized


def _aggregate_usage(raw_responses) -> Dict[str, Any]:
    """Sum token usage across all model responses."""
    input_tokens = 0
    output_tokens = 0
    for resp in raw_responses:
        u = resp.usage
        input_tokens += u.input_tokens or 0
        output_tokens += u.output_tokens or 0
    return {
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "total_tokens": input_tokens + output_tokens,
        "requests": len(raw_responses),
    }


def _handle_max_turns(info) -> RunErrorHandlerResult:
    """Return partial output instead of raising when the agent hits max turns."""
    log.warning("Max turns exceeded — returning partial result for validation")
    return RunErrorHandlerResult(
        final_output="MAX_TURNS_EXCEEDED",
        include_in_history=True,
    )


async def run_once(agent: Agent, goal: str) -> Tuple[List[Dict[str, str]], list, str, Dict[str, Any]]:
    """Run a single task through an agent and return (messages, raw_trace, system_prompt, usage).

    *messages* are normalized for validators; *raw_trace* is the full
    JSON-serializable execution trace including all tool calls and outputs;
    *system_prompt* is the instructions the agent was initialized with;
    *usage* is aggregated token usage across all LLM calls.
    """
    result = await Runner.run(
        agent, goal, max_turns=100,
        error_handlers={"max_turns": _handle_max_turns},
    )
    raw_trace = result.to_input_list()
    system_prompt = agent.instructions if isinstance(agent.instructions, str) else ""
    usage = _aggregate_usage(result.raw_responses)
    return normalize_messages(raw_trace), raw_trace, system_prompt, usage
