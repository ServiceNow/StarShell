"""StarShell MCP agent — domain-aware MCP server with rich tool sets."""

from contextlib import asynccontextmanager
from typing import Any, Dict

from agents import Agent
from agents.mcp import MCPServerStdio

from ..config import build_mcp_env, resolve_domain
from ..model import get_model, get_model_settings
from ..prompt import build_instructions
from ..repl import run_repl
from . import TruncatingMCPServer, run_once


def _mcp_server_params(domain: str, env: dict) -> tuple[str, dict]:
    """Return ``(server_name, MCPServerStdio params)`` for *domain*."""
    env_domain = resolve_domain(domain)
    if env_domain == "servicenow":
        return "ServiceNow", {
            "command": "servicenow-mcp",
            "args": [],
            "env": env,
        }
    if env_domain == "gitlab":
        return "GitLab", {
            "command": "npx",
            "args": ["github:patricebechard/gitlab-mcp"],
            "env": env,
        }
    if env_domain == "erpnext":
        return "ERPNext", {
            "command": "npx",
            "args": ["github:patricebechard/erpnext-mcp-server"],
            "env": env,
        }
    raise ValueError(f"Unknown MCP domain {domain!r}")


@asynccontextmanager
async def create_mcp_agent(domain: str = "servicenow", model_id: str | None = None):
    """Eval factory: StarShell MCP agent."""
    mcp_env = build_mcp_env(domain)
    instructions = build_instructions(domain, "mcp", eval_mode=True)
    server_name, params = _mcp_server_params(domain, mcp_env)

    async with MCPServerStdio(
        name=server_name, params=params, client_session_timeout_seconds=120,
    ) as server:
        agent = Agent(
            name="StarShell MCP",
            model=get_model(model_id),
            model_settings=get_model_settings(model_id),
            instructions=instructions,
            mcp_servers=[TruncatingMCPServer(server)],
        )

        async def run_agent(goal: str, task_config: Dict[str, Any]):
            return await run_once(agent, goal)

        yield run_agent


async def main(domain: str = "servicenow", model_id: str | None = None):
    mcp_env = build_mcp_env(domain)
    instructions = build_instructions(domain, "mcp")
    server_name, params = _mcp_server_params(domain, mcp_env)

    async with MCPServerStdio(
        name=server_name, params=params, client_session_timeout_seconds=120,
    ) as server:
        agent = Agent(
            name="StarShell MCP",
            model=get_model(model_id),
            model_settings=get_model_settings(model_id),
            instructions=instructions,
            mcp_servers=[server],
        )
        await run_repl(agent, banner="StarShell MCP")
