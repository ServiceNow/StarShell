"""StarShell Playwright agent — browser automation via Playwright MCP."""

import json
import logging
import os
import tempfile
from contextlib import asynccontextmanager
from typing import Any, Dict

from agents import Agent
from agents.mcp import MCPServerStdio, ToolFilterStatic

from ..config import build_playwright_config, build_playwright_login_url, dotenv, load_domain
from ..model import get_model, get_model_settings
from ..prompt import build_instructions
from ..repl import run_repl
from . import TruncatingMCPServer, run_once

log = logging.getLogger(__name__)


async def _gitlab_form_login(server) -> None:
    """Fill the GitLab sign-in form to establish a _gitlab_session cookie.

    GitLab's UI uses cookie-based sessions; the toolkit proxy headers authenticate
    API calls but don't establish a session for browser navigation.
    """
    user = dotenv.get("GITLAB_USERNAME", "")
    pwd = dotenv.get("GITLAB_PASSWORD", "")
    if not (user and pwd):
        log.warning("GITLAB_USERNAME / GITLAB_PASSWORD not set; skipping form login")
        return

    runtime = load_domain("gitlab")
    sign_in_url = f"{runtime.instance_url}/users/sign_in"
    log.info("Navigating to GitLab sign-in")
    await server.call_tool("browser_navigate", {"url": sign_in_url})

    # Creds embedded into the JS via json.dumps (safe escaping). Don't log the
    # script — only log the return value ("submitted" / "no-form" / "no-fields").
    script = (
        "() => {"
        "  const form = document.getElementById('new_user');"
        "  if (!form) return 'no-form';"
        "  const login = form.querySelector('input[name=\"user[login]\"]');"
        "  const passwd = form.querySelector('input[name=\"user[password]\"]');"
        "  if (!login || !passwd) return 'no-fields';"
        f"  login.value = {json.dumps(user)};"
        f"  passwd.value = {json.dumps(pwd)};"
        "  form.submit();"
        "  return 'submitted';"
        "}"
    )
    try:
        result = await server.call_tool("browser_evaluate", {"function": script})
        log.info("GitLab form-login result: %s", result)
    except Exception as exc:
        log.warning("GitLab form-login failed: %s", exc)


async def _playwright_login(server, domain: str) -> None:
    """Establish a browser session for the domain (URL-login or form-login)."""
    login_url = build_playwright_login_url(domain)
    if login_url:
        log.info("Logging in via URL for domain %s", domain)
        await server.call_tool("browser_navigate", {"url": login_url})
        log.info("Login navigation complete")
        return
    if domain == "gitlab":
        await _gitlab_form_login(server)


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
