"""StarShell Playwright agent — browser automation via Playwright MCP."""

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

log = logging.getLogger(__name__)


async def _playwright_login(server, domain: str) -> None:
    """Navigate to the domain's login URL to establish a browser session."""
    login_url = build_playwright_login_url(domain)
    if not login_url:
        return
    log.info("Logging in via URL for domain %s", domain)
    await server.call_tool("browser_navigate", {"url": login_url})
    log.info("Login navigation complete")


@asynccontextmanager
async def create_playwright_agent(domain: str = "servicenow", model_id: str | None = None):
    """Eval factory: StarShell Playwright agent with headless browser."""
    pw_config = build_playwright_config(domain)
    config_file = tempfile.NamedTemporaryFile(
        mode="w", suffix=".json", prefix="playwright_mcp_", delete=False
    )
    json.dump(pw_config, config_file)
    config_file.close()
    config_path = config_file.name

    instructions = build_instructions(domain, "playwright", eval_mode=True)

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
            # Log in before the agent starts
            await _playwright_login(server, domain)

            agent = Agent(
                name="StarShell Playwright",
                model=get_model(model_id),
                model_settings=get_model_settings(model_id),
                instructions=instructions,
                mcp_servers=[TruncatingMCPServer(server)],
            )

            async def run_agent(goal: str, task_config: Dict[str, Any]):
                return await run_once(agent, goal)

            yield run_agent
    finally:
        os.unlink(config_path)


async def main(domain: str = "servicenow", model_id: str | None = None):
    pw_config = build_playwright_config(domain)
    instructions = build_instructions(domain, "playwright")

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
            # Log in before the agent starts
            await _playwright_login(playwright_server, domain)

            agent = Agent(
                name="StarShell Playwright",
                model=get_model(model_id),
                model_settings=get_model_settings(model_id),
                instructions=instructions,
                mcp_servers=[playwright_server],
            )
            await run_repl(agent, banner="StarShell Playwright")
    finally:
        os.unlink(config_path)
