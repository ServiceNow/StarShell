"""StarShell MAS (Multi-Agent System) — planner/executor pattern.

Two-phase approach:
1. **Planner** researches docs/skills and produces a numbered step-by-step plan.
2. **Executor** follows the plan, making API calls and completing the task.

Both agents share the same terminal tool and domain knowledge.
"""

import time
from contextlib import asynccontextmanager
from typing import Any, Dict

from agents import Agent, Runner

from ..model import get_model, get_model_settings
from ..prompt import DOMAINS, build_instructions
from . import RunAgentFn, _aggregate_usage, _handle_max_turns, normalize_messages
from .bash import _make_terminal

# ---------------------------------------------------------------------------
# Prompts
# ---------------------------------------------------------------------------

PLANNER_SUFFIX = """
Remember: research thoroughly, then output a numbered plan. Do NOT execute \
the plan yourself.
"""


def _build_planner_prefix(
    domain_name: str,
    include_docs: bool,
    include_skills: bool,
) -> str:
    """Build the planner prefix, adapting to available resources."""
    # Opening line
    resources = []
    if include_docs:
        resources.append(f"{domain_name} documentation")
    resources.append("the live instance")
    resource_str = " and ".join(resources)

    lines = [
        f"You are the PLANNER in a two-phase multi-agent system for {domain_name}. "
        f"You have terminal access to {resource_str}.",
        "",
    ]

    # Job description
    research_targets = []
    if include_docs:
        research_targets.append("documentation")
    if include_skills:
        research_targets.append("skills")
    if research_targets:
        lines.append(
            f"Your job is to research the available {' and '.join(research_targets)}, "
            "then produce a detailed, numbered, step-by-step plan for completing "
            "the user's task."
        )
    else:
        lines.append(
            "Your job is to research the live instance and produce a detailed, "
            "numbered, step-by-step plan for completing the user's task."
        )
    lines.append("")

    # Rules
    browse_targets = []
    if include_docs:
        browse_targets.append("docs/")
    if include_skills:
        browse_targets.append("skills/")

    lines.append("## Rules\n")
    if browse_targets:
        lines.append(
            f"- Use the terminal to browse {' and '.join(browse_targets)} "
            "(ls, cat, grep, find, tree)."
        )
    lines.append(
        "- You may make read-only API calls (GET requests) to discover available "
        "endpoints, field names, or current state."
    )
    lines.append("- Do **NOT** make any state-changing API calls (POST, PUT, PATCH, DELETE).")
    lines.append("- Do **NOT** attempt to complete the task yourself.")
    lines.append("")

    # Output format
    lines.append("## Output format\n")
    lines.append("End your response with a clearly labelled plan:\n")
    lines.append("### Plan\n1. <step>\n2. <step>\n...\n")
    lines.append(
        "Include specific details: endpoint paths, field names, parameter values, "
        "and any information the executor will need.\n"
    )

    return "\n".join(lines)

def _build_executor_prefix(
    domain_name: str,
    include_docs: bool,
    include_skills: bool,
) -> str:
    """Build the executor prefix, adapting to available resources."""
    resources = []
    if include_docs:
        resources.append(f"{domain_name} documentation")
    resources.append("the live instance")
    resource_str = " and ".join(resources)

    lines = [
        f"You are the EXECUTOR in a two-phase multi-agent system for {domain_name}. "
        f"You have terminal access to {resource_str}.",
        "",
        "A planner has already researched the task and produced a step-by-step plan "
        "for you. Your job is to follow the plan and complete the task.",
        "",
        "## Rules\n",
        "- Follow the plan step by step.",
        "- If a step fails or the plan has a mistake, adapt intelligently — but stay "
        "as close to the plan as possible.",
    ]
    if include_docs:
        lines.append(
            "- You may consult docs/ if you need additional context beyond what "
            "the plan provides."
        )
    if include_skills:
        lines.append(
            "- You may read and write skills/ to leverage or record knowledge "
            "for future tasks."
        )
    lines.append(
        "- When you complete the task, always provide the user with a direct URL link "
        "to the relevant record or page so they can verify the result."
    )
    lines.append("\n")

    return "\n".join(lines)

EXECUTOR_PLAN_HEADER = """

## Plan from the planner

"""


# ---------------------------------------------------------------------------
# Factory
# ---------------------------------------------------------------------------

@asynccontextmanager
async def create_mas_agent(
    domain: str = "servicenow",
    include_docs: bool = True,
    include_skills: bool = True,
    model_id: str | None = None,
):
    """Eval factory: two-phase planner/executor MAS agent."""
    domain_name = DOMAINS[domain]["name"]
    planner_base = build_instructions(
        domain, "bash", eval_mode=True,
        include_docs=include_docs, include_skills=include_skills,
        include_post_examples=False, include_role_intro=False,
    )
    executor_base_instructions = build_instructions(
        domain, "bash", eval_mode=True,
        include_docs=include_docs, include_skills=include_skills,
        include_role_intro=False,
    )
    planner_prefix = _build_planner_prefix(domain_name, include_docs, include_skills)
    planner_instructions = planner_prefix + planner_base + PLANNER_SUFFIX
    executor_prefix = _build_executor_prefix(domain_name, include_docs, include_skills)
    executor_base = executor_prefix + executor_base_instructions

    terminal_tool = _make_terminal(domain)
    model = get_model(model_id)
    model_settings = get_model_settings(model_id)

    planner_agent = Agent(
        name="StarShell-Planner",
        model=model,
        model_settings=model_settings,
        instructions=planner_instructions,
        tools=[terminal_tool],
    )

    async def run_agent(goal: str, task_config: Dict[str, Any]):
        # Phase 1: Planner
        t0 = time.time()
        plan_result = await Runner.run(planner_agent, goal, max_turns=100)
        planner_time = time.time() - t0
        plan_trace = plan_result.to_input_list()

        # Extract plan text from the planner's final assistant message
        plan_text = plan_result.final_output or ""

        # Phase 2: Executor (rebuilt per call — plan baked into system prompt)
        executor_instructions = (
            executor_base + EXECUTOR_PLAN_HEADER + plan_text
        )
        executor_agent = Agent(
            name="StarShell-Executor",
            model=model,
            model_settings=model_settings,
            instructions=executor_instructions,
            tools=[terminal_tool],
        )
        t1 = time.time()
        exec_result = await Runner.run(
            executor_agent, goal, max_turns=100,
            error_handlers={"max_turns": _handle_max_turns},
        )
        executor_time = time.time() - t1
        exec_trace = exec_result.to_input_list()

        # Tag traces with phase for debugging
        for entry in plan_trace:
            entry["_mas_phase"] = "planner"
        for entry in exec_trace:
            entry["_mas_phase"] = "executor"

        # Insert phase separators so the viewer shows clear boundaries
        planner_header = {
            "role": "assistant",
            "content": [{"type": "output_text", "text": "═══ PLANNER PHASE ═══"}],
            "_mas_phase": "separator",
        }
        executor_header = {
            "role": "assistant",
            "content": [{"type": "output_text", "text": "═══ EXECUTOR PHASE ═══"}],
            "_mas_phase": "separator",
        }

        combined_trace = [planner_header] + plan_trace + [executor_header] + exec_trace

        planner_messages = normalize_messages(plan_trace)
        executor_messages = normalize_messages(exec_trace)
        combined_messages = (
            [{"role": "assistant", "content": "═══ PLANNER PHASE ═══"}]
            + planner_messages
            + [{"role": "assistant", "content": "═══ EXECUTOR PHASE ═══"}]
            + executor_messages
        )

        # Per-phase stats
        planner_tool_calls = sum(1 for e in plan_trace if e.get("type") == "function_call")
        executor_tool_calls = sum(1 for e in exec_trace if e.get("type") == "function_call")

        planner_usage = _aggregate_usage(plan_result.raw_responses)
        executor_usage = _aggregate_usage(exec_result.raw_responses)
        usage = _aggregate_usage(
            plan_result.raw_responses + exec_result.raw_responses
        )
        usage["planner"] = {
            **planner_usage,
            "time_s": round(planner_time, 2),
            "num_messages": len(planner_messages),
            "num_tool_calls": planner_tool_calls,
            "system_prompt": planner_instructions,
        }
        usage["executor"] = {
            **executor_usage,
            "time_s": round(executor_time, 2),
            "num_messages": len(executor_messages),
            "num_tool_calls": executor_tool_calls,
            "system_prompt": executor_instructions,
        }
        usage["plan_text"] = plan_text

        # Combine both system prompts as fallback for non-MAS-aware consumers
        combined_system_prompt = (
            "═══ PLANNER SYSTEM PROMPT ═══\n\n"
            + planner_instructions
            + "\n\n═══ EXECUTOR SYSTEM PROMPT ═══\n\n"
            + executor_instructions
        )

        return combined_messages, combined_trace, combined_system_prompt, usage

    yield run_agent


# ---------------------------------------------------------------------------
# Interactive REPL
# ---------------------------------------------------------------------------

async def main(
    domain: str = "servicenow",
    include_docs: bool = True,
    include_skills: bool = True,
    model_id: str | None = None,
):
    """Interactive two-phase REPL for the MAS agent."""
    domain_name = DOMAINS[domain]["name"]
    planner_base = build_instructions(
        domain, "bash", include_docs=include_docs, include_skills=include_skills,
        include_post_examples=False, include_role_intro=False,
    )
    executor_base_instructions = build_instructions(
        domain, "bash", include_docs=include_docs, include_skills=include_skills,
        include_role_intro=False,
    )
    planner_prefix = _build_planner_prefix(domain_name, include_docs, include_skills)
    planner_instructions = planner_prefix + planner_base + PLANNER_SUFFIX
    executor_prefix = _build_executor_prefix(domain_name, include_docs, include_skills)
    executor_base = executor_prefix + executor_base_instructions

    terminal_tool = _make_terminal(domain)
    model = get_model(model_id)
    model_settings = get_model_settings(model_id)

    planner_agent = Agent(
        name="StarShell-Planner",
        model=model,
        model_settings=model_settings,
        instructions=planner_instructions,
        tools=[terminal_tool],
    )

    print("StarShell MAS — planner/executor (type 'quit' to exit)")
    print("-" * 40)

    while True:
        try:
            user_input = input("\n> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nBye!")
            break

        if not user_input:
            continue
        if user_input.lower() in ("quit", "exit"):
            print("Bye!")
            break

        # Phase 1: Planner
        print("\n[Planner] Researching and building plan...")
        plan_result = await Runner.run(planner_agent, user_input, max_turns=100)
        plan_text = plan_result.final_output or ""
        print(f"\n[Plan]\n{plan_text}")

        # Phase 2: Executor
        print("\n[Executor] Executing plan...")
        executor_instructions = executor_base + EXECUTOR_PLAN_HEADER + plan_text
        executor_agent = Agent(
            name="StarShell-Executor",
            model=model,
            model_settings=model_settings,
            instructions=executor_instructions,
            tools=[terminal_tool],
        )
        exec_result = await Runner.run(
            executor_agent, user_input, max_turns=100,
            error_handlers={"max_turns": _handle_max_turns},
        )
        print(f"\n[Result]\n{exec_result.final_output}")
