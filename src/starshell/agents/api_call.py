"""StarShell API-call agent — single generic HTTP tool, auth handled automatically."""

import json
from contextlib import asynccontextmanager
from typing import Any, Dict

import requests
from agents import Agent, function_tool

from ..config import load_domain
from ..model import get_model, get_model_settings
from ..prompt import build_instructions
from ..repl import run_repl
from . import run_once, truncate_output


def _do_api_call(
    base_url: str,
    headers: Dict[str, str],
    method: str,
    path: str,
    body: Dict[str, Any] | None = None,
    query: Dict[str, Any] | None = None,
) -> str:
    """Issue the HTTP request and format the result as a truncated string."""
    url = base_url + path
    try:
        resp = requests.request(
            method.upper(), url, headers=headers, params=query, json=body, timeout=30,
        )
        try:
            text = json.dumps(resp.json(), indent=2)
        except ValueError:
            text = resp.text
        output = f"[{resp.status_code}] {text or '[empty body]'}"
    except requests.RequestException as exc:
        output = f"[error] {exc}"
    return truncate_output(output)


def _make_api_call(domain: str = "servicenow"):
    """Return an api_call function_tool bound to *domain*'s instance + auth."""
    runtime = load_domain(domain)
    base_url = runtime.instance_url
    headers = {"Content-Type": "application/json", **runtime.extra_headers}

    @function_tool(strict_mode=False)
    def api_call(
        method: str,
        path: str,
        body: Dict[str, Any] | None = None,
        query: Dict[str, Any] | None = None,
    ) -> str:
        """Make an authenticated HTTP request to the platform's REST API.

        Authentication is handled automatically — do not pass auth headers yourself.

        Args:
            method: HTTP method (GET, POST, PUT, PATCH, DELETE).
            path: Path relative to the instance root, e.g. "/api/now/table/incident".
            body: JSON request body, for POST/PUT/PATCH requests.
            query: Query string parameters as a dict.
        """
        return _do_api_call(base_url, headers, method, path, body, query)

    return api_call


@asynccontextmanager
async def create_api_call_agent(domain: str = "servicenow", model_id: str | None = None):
    """Eval factory: StarShell api_call agent."""
    instructions = build_instructions(domain, "api_call", eval_mode=True)
    tool = _make_api_call(domain)
    eval_agent = Agent(
        name="StarShell API",
        model=get_model(model_id),
        model_settings=get_model_settings(model_id),
        instructions=instructions,
        tools=[tool],
    )

    async def run_agent(goal: str, task_config: Dict[str, Any]):
        return await run_once(eval_agent, goal)

    yield run_agent


async def main(domain: str = "servicenow", model_id: str | None = None):
    instructions = build_instructions(domain, "api_call")
    tool = _make_api_call(domain)
    ag = Agent(
        name="StarShell API",
        model=get_model(model_id),
        model_settings=get_model_settings(model_id),
        instructions=instructions,
        tools=[tool],
    )
    await run_repl(ag, banner="StarShell API")
