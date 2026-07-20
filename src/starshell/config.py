"""Shared configuration: env loading, URLs, headers, shell env."""

from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass
from pathlib import Path

log = logging.getLogger(__name__)

from dotenv import dotenv_values

# Project root is three levels up from this file (src/starshell/config.py → starshell/).
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent

# Load config: .env file as defaults, os.environ (--env flags) takes precedence.
# Docker --env-file preserves quotes literally; dotenv_values strips them.
# We strip surrounding quotes from os.environ values to normalize both paths.
_env_from_os = {k: v.strip("'\"") for k, v in os.environ.items()}
dotenv = {**dotenv_values(PROJECT_ROOT / ".env"), **_env_from_os}

# Propagate cleaned values back into os.environ so libraries like LiteLLM
# (which read AWS_* vars directly from os.environ) get quote-free values.
os.environ.update(dotenv)

# Expose variable names for system prompts.
env_var_names = sorted(dotenv.keys())

# ---------------------------------------------------------------------------
# Domain-aware configuration
# ---------------------------------------------------------------------------

_DOMAIN_ENV = {
    "servicenow": {
        "url_var": "SERVICENOW_INSTANCE_URL",
        "headers_var": "SERVICENOW_EXTRA_HTTP_HEADERS",
    },
    "gitlab": {
        "url_var": "GITLAB_BASE_URL",
        "headers_var": "GITLAB_EXTRA_HTTP_HEADERS",
    },
    "erpnext": {
        "url_var": "ERPNEXT_URL",
        "headers_var": "ERPNEXT_EXTRA_HTTP_HEADERS",
    },
}

# Benchmark/dataset domains that aren't themselves a live environment — their
# tasks run against one of the domains above. Keyed by the part before the
# first "_", so versioned dataset domains (e.g. "esmeralda_20260622") alias
# the same way as the unversioned name.
_DOMAIN_ALIASES = {
    "esmeralda": "servicenow",
}


def resolve_domain(domain: str) -> str:
    """Map a benchmark domain (possibly version-suffixed) to its underlying
    live-environment domain, e.g. "esmeralda_20260622" -> "servicenow".
    """
    if domain in _DOMAIN_ENV:
        return domain
    base = domain.split("_", 1)[0]
    return _DOMAIN_ALIASES.get(base, domain)


@dataclass(frozen=True)
class DomainRuntime:
    """Resolved runtime configuration for a single domain."""

    domain: str
    instance_url: str
    extra_headers: dict
    shell_env: dict


def load_domain(domain: str) -> DomainRuntime:
    """Load runtime configuration for *domain* from the environment."""
    env_domain = resolve_domain(domain)
    if env_domain not in _DOMAIN_ENV:
        raise ValueError(f"Unknown domain {domain!r}; choose from {list(_DOMAIN_ENV)}")

    cfg = _DOMAIN_ENV[env_domain]

    instance_url = dotenv.get(cfg["url_var"], "").rstrip("/")

    raw = dotenv.get(cfg["headers_var"], "").strip().strip("'\"")
    headers = json.loads(raw or "{}")

    curl_value = " ".join(f'-H "{k}: {v}"' for k, v in headers.items())

    env = {**os.environ, **dotenv}
    env[cfg["url_var"]] = instance_url
    env[cfg["headers_var"]] = curl_value

    return DomainRuntime(
        domain=domain,
        instance_url=instance_url,
        extra_headers=headers,
        shell_env=env,
    )


# ---------------------------------------------------------------------------
# Backward-compatible globals (used by app.py and others)
# ---------------------------------------------------------------------------

_sn = load_domain("servicenow")
snow_instance_url = _sn.instance_url
extra_headers = _sn.extra_headers
shell_env = _sn.shell_env


# ---------------------------------------------------------------------------
# Builder helpers (parameterized by domain)
# ---------------------------------------------------------------------------

def build_mcp_env(domain: str = "servicenow") -> dict:
    """Build env dict for an MCP subprocess."""
    runtime = load_domain(domain)
    mcp_env = {**os.environ, **dotenv}
    env_domain = resolve_domain(domain)

    if env_domain == "servicenow":
        mcp_env.update({
            "SERVICENOW_INSTANCE_URL": runtime.instance_url,
            "SERVICENOW_USERNAME": dotenv.get("SERVICENOW_INSTANCE_UNAME", ""),
            "SERVICENOW_PASSWORD": dotenv.get("SERVICENOW_INSTANCE_PWD", ""),
            "SERVICENOW_AUTH_TYPE": "basic",
        })
        if runtime.extra_headers:
            mcp_env["SERVICENOW_EXTRA_HTTP_HEADERS"] = json.dumps(runtime.extra_headers)
        log.info("MCP env SERVICENOW_EXTRA_HTTP_HEADERS set: %s", bool(runtime.extra_headers))
        log.debug("MCP env headers keys: %s", list(runtime.extra_headers.keys()) if runtime.extra_headers else [])
    elif env_domain == "gitlab":
        gitlab_token = dotenv.get("GITLAB_TOKEN", "")
        mcp_env.update({
            "GITLAB_URL": runtime.instance_url,
            "GITLAB_TOKEN": gitlab_token,
            "GITLAB_PERSONAL_ACCESS_TOKEN": gitlab_token,
            "GITLAB_API_URL": runtime.instance_url + "/api/v4",
        })
        if runtime.extra_headers:
            mcp_env["GITLAB_EXTRA_HTTP_HEADERS"] = json.dumps(runtime.extra_headers)
    elif env_domain == "erpnext":
        mcp_env.update({
            "ERPNEXT_URL": runtime.instance_url,
            "ERPNEXT_API_KEY": dotenv.get("ERPNEXT_API_KEY", ""),
            "ERPNEXT_API_SECRET": dotenv.get("ERPNEXT_API_SECRET", ""),
        })
        if runtime.extra_headers:
            mcp_env["ERPNEXT_EXTRA_HTTP_HEADERS"] = json.dumps(runtime.extra_headers)

    return mcp_env


def build_playwright_config(domain: str = "servicenow") -> dict:
    """Build a Playwright MCP config dict with auth headers."""
    runtime = load_domain(domain)
    config: dict = {
        "browser": {
            # --no-sandbox required for Chrome inside Docker containers
            "launchOptions": {"args": ["--no-sandbox"]},
        },
    }
    if runtime.extra_headers:
        config["browser"]["contextOptions"] = {
            "extraHTTPHeaders": runtime.extra_headers,
        }
    return config


def build_playwright_login_url(domain: str = "servicenow") -> str | None:
    """Return a URL that logs the browser into the instance, or None."""
    from urllib.parse import quote

    runtime = load_domain(domain)
    url = runtime.instance_url

    if resolve_domain(domain) == "servicenow":
        uname = dotenv.get("SERVICENOW_INSTANCE_UNAME", "")
        pwd = dotenv.get("SERVICENOW_INSTANCE_PWD", "")
        if uname and pwd:
            return (
                f"{url}/login.do"
                f"?user_name={quote(uname)}"
                f"&user_password={quote(pwd)}"
                f"&sys_action=sysverb_login"
            )
    # Other domains: no URL-based login (yet)
    return None
