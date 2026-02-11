"""StarShell hybrid agent — terminal tool + Playwright browser."""

import json
import logging
import os
import tempfile
from contextlib import asynccontextmanager
from typing import Any, Dict

from agents import Agent
from agents.mcp import MCPServerStdio, ToolFilterStatic

from ..config import build_playwright_config, build_playwright_login_url, load_domain
from ..model import get_model, get_model_settings
from ..prompt import build_instructions
from ..repl import run_repl
from . import TruncatingMCPServer, run_once
from .bash import _make_terminal
from .playwright import _playwright_login

log = logging.getLogger(__name__)


@asynccontextmanager
async def create_hybrid_agent(
    domain: str = "servicenow",
    include_docs: bool = True,
    include_skills: bool = True,
    model_id: str | None = None,
):
    """Eval factory: StarShell hybrid agent with terminal + browser."""
    pw_config = build_playwright_config(domain)
    config_file = tempfile.NamedTemporaryFile(
        mode="w", suffix=".json", prefix="playwright_mcp_", delete=False
    )
    json.dump(pw_config, config_file)
    config_file.close()
    config_path = config_file.name

    instructions = build_instructions(
        domain, "hybrid", eval_mode=True,
        include_docs=include_docs, include_skills=include_skills,
    )
    terminal_tool = _make_terminal(domain)

    try:
        async with MCPServerStdio(
            name="Playwright",
            params={
                "command": "npx",
                "args": [
                    "@playwright/mcp",
                    "--headless",
                    "--config",
                    config_path,
                ],
            },
            client_session_timeout_seconds=120,
            tool_filter=ToolFilterStatic(blocked_tool_names=["browser_install"]),
        ) as server:
            await _playwright_login(server, domain)

            agent = Agent(
                name="StarShell Hybrid",
                model=get_model(model_id),
                model_settings=get_model_settings(model_id),
                instructions=instructions,
                tools=[terminal_tool],
                mcp_servers=[TruncatingMCPServer(server)],
            )

            async def run_agent(goal: str, task_config: Dict[str, Any]):
                return await run_once(agent, goal)

            yield run_agent
    finally:
        os.unlink(config_path)


async def main(
    domain: str = "servicenow",
    include_docs: bool = True,
    include_skills: bool = True,
    model_id: str | None = None,
):
    """Interactive REPL for the hybrid agent."""
    pw_config = build_playwright_config(domain)
    instructions = build_instructions(
        domain, "hybrid",
        include_docs=include_docs, include_skills=include_skills,
    )
    terminal_tool = _make_terminal(domain)

    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".json", prefix="playwright_mcp_", delete=False
    ) as f:
        json.dump(pw_config, f)
        config_path = f.name

    try:
        async with MCPServerStdio(
            name="Playwright",
            params={
                "command": "npx",
                "args": [
                    "@playwright/mcp",
                    "--headless",
                    "--config", config_path,
                ],
            },
            client_session_timeout_seconds=120,
            tool_filter=ToolFilterStatic(blocked_tool_names=["browser_install"]),
        ) as playwright_server:
            await _playwright_login(playwright_server, domain)

            agent = Agent(
                name="StarShell Hybrid",
                model=get_model(model_id),
                model_settings=get_model_settings(model_id),
                instructions=instructions,
                tools=[terminal_tool],
                mcp_servers=[playwright_server],
            )
            await run_repl(agent, banner="StarShell Hybrid")
    finally:
        os.unlink(config_path)
