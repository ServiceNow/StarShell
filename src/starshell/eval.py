"""Shared evaluation core for single-task execution."""

import ast
import json
import logging
import re
import time
from functools import partial
from pathlib import Path
from typing import Any, Dict, List

from starshell.agents import RunAgentFn

log = logging.getLogger(__name__)


# OpenRouter pricing in USD per 1M tokens (input, output).
# Fallback for models litellm's registry doesn't cover yet.
_OPENROUTER_PRICES = {
    "openrouter/google/gemma-4-31b-it": (0.12, 0.37),
    "openrouter/qwen/qwen3.6-27b": (0.30, 3.20),
}


def compute_cost(usage: dict, model_id: str) -> float:
    """Compute cost in USD from token usage via litellm pricing."""
    inp = usage.get("input_tokens", 0)
    out = usage.get("output_tokens", 0)
    if not inp and not out:
        return 0.0
    if model_id in _OPENROUTER_PRICES:
        per_in, per_out = _OPENROUTER_PRICES[model_id]
        return (inp * per_in + out * per_out) / 1_000_000
    try:
        from litellm import cost_per_token
        prompt_cost, completion_cost = cost_per_token(
            model=model_id, prompt_tokens=inp, completion_tokens=out,
        )
        return prompt_cost + completion_cost
    except Exception:
        return 0.0


def sanitize_name(s: str) -> str:
    """Turn an arbitrary string into a filesystem-safe slug."""
    s = s.rsplit("/", 1)[-1]
    return re.sub(r"[^a-zA-Z0-9]+", "-", s).strip("-")


def run_validation(
    validation_code: str,
    messages: List[Dict[str, str]],
    task_config: Dict[str, Any],
) -> int:
    """Execute the per-task validation function."""
    namespace: Dict[str, Any] = {}
    exec(validation_code, namespace)
    return namespace["validate"](messages, task_config)


def create_agent_factory(
    agent_type: str,
    domain: str,
    model_id: str | None = None,
    include_docs: bool = True,
    include_skills: bool = True,
) -> partial:
    """Return a partial(...) that yields an async context manager for the agent."""
    from starshell.agents.bash import create_bash_agent
    from starshell.agents.mcp import create_mcp_agent
    from starshell.agents.playwright import create_playwright_agent

    if agent_type == "bash":
        return partial(create_bash_agent, domain=domain,
                       include_docs=include_docs, include_skills=include_skills,
                       model_id=model_id)
    elif agent_type == "mcp":
        return partial(create_mcp_agent, domain=domain, model_id=model_id)
    elif agent_type == "api_call":
        from starshell.agents.api_call import create_api_call_agent
        return partial(create_api_call_agent, domain=domain, model_id=model_id)
    elif agent_type == "playwright":
        return partial(create_playwright_agent, domain=domain, model_id=model_id)
    elif agent_type == "mas":
        from starshell.agents.mas import create_mas_agent
        return partial(create_mas_agent, domain=domain,
                       include_docs=include_docs, include_skills=include_skills,
                       model_id=model_id)
    elif agent_type == "hybrid":
        from starshell.agents.hybrid import create_hybrid_agent
        return partial(create_hybrid_agent, domain=domain,
                       include_docs=include_docs, include_skills=include_skills,
                       model_id=model_id)
    raise ValueError(f"Unknown agent type: {agent_type}")


async def run_single_task(
    run_agent: RunAgentFn,
    sample: Dict[str, Any],
    task_dir: Path,
) -> Dict[str, Any]:
    """Core single-task eval: pre-validate -> run agent -> validate -> write files.

    Args:
        run_agent: Callable(goal, task_config) -> (messages, trace).
        sample: Dict with keys: task_name, task_seed, goal, task_config, validation.
        task_dir: Directory to write trace.json and outcome.json.

    Returns:
        Outcome dict with score, timing, etc.
    """
    task_id = f"{sample['task_name']}.{sample['task_seed']}"
    task_dir.mkdir(parents=True, exist_ok=True)

    raw_config = sample.get("task_config", {})
    task_config = ast.literal_eval(raw_config) if isinstance(raw_config, str) else raw_config
    validation_code = sample.get("validation", "")

    # Pre-validation: skip if already solved
    if validation_code:
        try:
            pre_score = run_validation(
                validation_code, [{"role": "assistant", "content": ""}], task_config
            )
        except Exception:
            pre_score = 0
        if pre_score == 1:
            log.warning("SKIPPED -- task %s already solved before agent ran", task_id)
            outcome = {
                "task_id": task_id, "task_name": sample["task_name"],
                "task_seed": sample["task_seed"], "goal": sample["goal"],
                "score": -1, "agent_time_s": 0, "num_messages": 0, "skipped": True,
            }
            _write_task_files(task_dir, [], outcome)
            return outcome

    # Run agent
    t0 = time.time()
    usage = {}
    try:
        messages, trace, system_prompt, usage = await run_agent(goal=sample["goal"], task_config=task_config)
    except Exception as exc:
        # Let retryable errors (rate limits, transient API failures) crash the
        # job so the scheduler can retry it.
        _exc_name = type(exc).__name__
        if "RateLimit" in _exc_name or "ServiceUnavailable" in _exc_name:
            log.error("Retryable error on %s: %s — letting job crash for retry", task_id, exc)
            raise
        log.exception("Agent failed on %s", task_id)
        messages, trace, system_prompt = [{"role": "assistant", "content": "AGENT_ERROR"}], [], ""
    agent_time = time.time() - t0

    # Validate
    score = 0
    if validation_code:
        try:
            score = run_validation(validation_code, messages, task_config)
        except Exception:
            log.exception("Validation failed on %s", task_id)

    # Build outcome
    last_agent_msg = ""
    for m in reversed(messages):
        if m.get("role") == "assistant":
            last_agent_msg = m["content"]
            break

    outcome = {
        "task_id": task_id, "task_name": sample["task_name"],
        "task_seed": sample["task_seed"], "goal": sample["goal"],
        "score": score, "agent_time_s": round(agent_time, 2),
        "num_messages": len(messages),
        "num_tool_calls": sum(1 for e in trace if e.get("type") == "function_call"),
        "last_agent_message": last_agent_msg,
        "system_prompt": system_prompt,
        "usage": usage,
    }
    _write_task_files(task_dir, trace, outcome)
    log.info("Done: %s  score=%d  time=%.1fs  messages=%d",
             task_id, score, agent_time, len(messages))
    return outcome


def _write_task_files(task_dir: Path, trace: list, outcome: dict) -> None:
    with open(task_dir / "trace.json", "w") as f:
        json.dump(trace, f, indent=2)
    with open(task_dir / "outcome.json", "w") as f:
        json.dump(outcome, f, indent=2)
