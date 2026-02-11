"""StarShell bash agent — terminal tool for docs + curl."""

import subprocess
from contextlib import asynccontextmanager
from typing import Any, Dict

from agents import Agent, function_tool

from ..config import PROJECT_ROOT, load_domain
from ..model import get_model, get_model_settings, model as default_model
from ..prompt import build_instructions
from ..repl import run_repl
from . import run_once, truncate_output


def _make_terminal(domain: str = "servicenow"):
    """Return a terminal function_tool bound to *domain*'s shell_env."""
    runtime = load_domain(domain)
    env = runtime.shell_env

    @function_tool
    def terminal(command: str) -> str:
        """Execute a bash command and return its output.

        Use standard shell commands to accomplish tasks:
        - Browse docs: ls, find, tree
        - Read docs: cat, head, tail, less
        - Search docs: grep -r, find -name
        - Manage skills: cat >, tee, rm (in ./skills/)
        - Call APIs: curl (use $ENV_VAR references for credentials)
        - Any other shell command

        Args:
            command: The bash command to execute.
        """
        try:
            result = subprocess.run(
                command,
                shell=True,
                capture_output=True,
                text=True,
                timeout=30,
                cwd=PROJECT_ROOT,
                env=env,
            )
            output = result.stdout
            if result.stderr:
                output += f"\n[stderr]\n{result.stderr}" if output else result.stderr
            if result.returncode != 0 and not output.strip():
                output = f"[exit code {result.returncode}]"
            output = output or "[no output]"
        except subprocess.TimeoutExpired:
            output = "[error] Command timed out after 30s."
        return truncate_output(output)

    return terminal


# Module-level agent for app.py (defaults to servicenow + default model)
agent = Agent(
    name="StarShell",
    model=default_model,
    instructions=build_instructions("servicenow", "bash"),
    tools=[_make_terminal("servicenow")],
)


@asynccontextmanager
async def create_bash_agent(
    domain: str = "servicenow",
    include_docs: bool = True,
    include_skills: bool = True,
    model_id: str | None = None,
):
    """Eval factory: StarShell bash agent with terminal tool."""
    instructions = build_instructions(
        domain,
        "bash",
        eval_mode=True,
        include_docs=include_docs,
        include_skills=include_skills,
    )
    terminal_tool = _make_terminal(domain)
    eval_agent = Agent(
        name="StarShell",
        model=get_model(model_id),
        model_settings=get_model_settings(model_id),
        instructions=instructions,
        tools=[terminal_tool],
    )

    async def run_agent(goal: str, task_config: Dict[str, Any]):
        return await run_once(eval_agent, goal)

    yield run_agent


async def main(
    domain: str = "servicenow",
    include_docs: bool = True,
    include_skills: bool = True,
    model_id: str | None = None,
):
    instructions = build_instructions(
        domain, "bash", include_docs=include_docs, include_skills=include_skills
    )
    terminal_tool = _make_terminal(domain)
    ag = Agent(
        name="StarShell",
        model=get_model(model_id),
        model_settings=get_model_settings(model_id),
        instructions=instructions,
        tools=[terminal_tool],
    )
    await run_repl(ag, banner="StarShell")
