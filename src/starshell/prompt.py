"""Prompt composition for multi-domain StarShell agents.

Single source of truth for all system instructions. Call ``build_instructions``
with a domain name and agent type to get the fully-assembled system prompt.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .config import DomainRuntime

# ---------------------------------------------------------------------------
# Domain metadata
# ---------------------------------------------------------------------------

# Pre-compute JSON payloads (avoids escaping issues in string literals).
_SN_POST_BODY = json.dumps({"short_description": "example"})
_GL_POST_BODY = json.dumps({"title": "example", "description": "example issue"})
_ERN_POST_BODY = json.dumps({"doctype": "Sales Order", "customer": "example"})

DOMAINS: dict[str, dict] = {
    "servicenow": {
        "name": "ServiceNow",
        "docs_description": (
            "Markdown files of ServiceNow documentation organized by topic hierarchy "
            "(e.g. docs/integrate/inbound-rest/concept/c_TableAPI.md). "
            "Each file has YAML frontmatter followed by markdown content."
        ),
        "api_get_example": (
            "eval curl -s $SERVICENOW_EXTRA_HTTP_HEADERS \\\\\n"
            "  -H '\"Content-Type: application/json\"' \\\\\n"
            "  '{url}/api/now/table/incident?sysparm_limit=5'"
        ),
        "api_filter_example": (
            "eval curl -s $SERVICENOW_EXTRA_HTTP_HEADERS \\\\\n"
            "  -H '\"Content-Type: application/json\"' \\\\\n"
            "  '{url}/api/now/table/incident"
            "?sysparm_query=active=true^ORDERBYDESCsys_created_on"
            "&sysparm_fields=number,short_description,state"
            "&sysparm_limit=10'"
        ),
        "api_post_example": (
            "eval curl -s -X POST $SERVICENOW_EXTRA_HTTP_HEADERS \\\\\n"
            "  -H '\"Content-Type: application/json\"' \\\\\n"
            "  -d '" + _SN_POST_BODY + "' \\\\\n"
            "  '{url}/api/now/table/incident'"
        ),
        "record_url_template": "{url}/now/nav/ui/classic/params/target/incident.do?sys_id=<sys_id>",
        "record_url_description": (
            "provide a direct URL link to the relevant ServiceNow record or "
            "page so they can verify the result"
        ),
        "list_url_instruction": (
            "- **When the task involves sorting or filtering a list**, always return "
            "a URL with explicit `sysparm_query` parameters that reproduce the result. "
            "For example:\n"
            "  `{url}/now/nav/ui/classic/params/target/incident_list.do"
            "?sysparm_query=ORDERBYDESCpriority`"
        ),
        "mcp_tool_categories": (
            "- **Incident Management** — create, update, comment, resolve, and list incidents\n"
            "- **Service Catalog** — manage catalog items, categories, variables, and catalogs\n"
            "- **Change Management** — create/update change requests, add tasks, submit for "
            "approval, approve/reject changes\n"
            "- **Knowledge Base** — create/manage knowledge bases, categories, articles; "
            "publish articles\n"
            "- **Agile / Project Management** — stories, epics, scrum tasks, projects, "
            "story dependencies\n"
            "- **User & Group Management** — create/update users and groups, manage membership\n"
            "- **Workflows** — list, create, update, delete workflows\n"
            "- **Script Includes** — list, create, update, delete script includes\n"
            "- **Changesets** — manage changesets, add files, commit, publish\n"
            "- **UI Policies** — create UI policies and policy actions for catalog forms"
        ),
        "playwright_tips": (
            "- Always check the page state after navigation or interaction.\n"
            "- If an element is not found, try taking a snapshot to see what's on the page.\n"
            "- For complex forms, fill fields one at a time and verify each step.\n"
            "- Use screenshots when visual context would help the user understand the result.\n"
            "- ServiceNow uses iframes extensively — you may need to interact with frames."
        ),
    },
    "gitlab": {
        "name": "GitLab",
        "docs_description": (
            "Markdown files of GitLab documentation organized by topic hierarchy "
            "(e.g. docs/api/merge_requests.md). "
            "Each file has YAML frontmatter followed by markdown content."
        ),
        "api_get_example": (
            "eval curl -s $GITLAB_EXTRA_HTTP_HEADERS \\\\\n"
            "  -H '\"Content-Type: application/json\"' \\\\\n"
            "  '{url}/api/v4/projects?per_page=5'"
        ),
        "api_post_example": (
            "eval curl -s -X POST $GITLAB_EXTRA_HTTP_HEADERS \\\\\n"
            "  -H '\"Content-Type: application/json\"' \\\\\n"
            "  -d '" + _GL_POST_BODY + "' \\\\\n"
            "  '{url}/api/v4/projects/1/issues'"
        ),
        "record_url_template": "{url}/<namespace>/<project>/-/issues/<id>",
        "record_url_description": (
            "provide a direct URL link to the relevant GitLab record "
            "(issue, merge request, pipeline, etc.) so they can verify the result"
        ),
        "list_url_instruction": (
            "- **When the user asks to list multiple items** (e.g. issues with a certain label, "
            "merge requests assigned to a user, projects a user contributed to), always provide "
            "a clickable GitLab URL that shows those results in the web UI. For example:\n"
            "  - Issues with label `bug`: `{url}/<namespace>/<project>/-/issues?label_name[]=bug`\n"
            "  - MRs assigned to a user: `{url}/<namespace>/<project>/-/merge_requests?assignee_username=<user>`\n"
            "  - All MRs by an author: `{url}/dashboard/merge_requests?author_username=<user>`\n"
            "  This lets the user click through and see the full, live list directly in GitLab."
        ),
        "mcp_tool_categories": (
            "- **Project Management** — create, update, list, and delete projects\n"
            "- **Issue Tracking** — create, update, comment on, and close issues\n"
            "- **Merge Requests** — create, review, approve, and merge MRs\n"
            "- **CI/CD Pipelines** — trigger, monitor, and manage pipelines and jobs\n"
            "- **Repository** — browse files, branches, tags, and commits\n"
            "- **User & Group Management** — manage users, groups, and memberships\n"
            "- **Wiki** — create and manage project wiki pages\n"
            "- **Snippets** — create and manage code snippets"
        ),
        "playwright_tips": (
            "- Always check the page state after navigation or interaction.\n"
            "- If an element is not found, try taking a snapshot to see what's on the page.\n"
            "- For complex forms, fill fields one at a time and verify each step.\n"
            "- Use screenshots when visual context would help the user understand the result.\n"
            "- GitLab uses dynamic JavaScript rendering — wait for elements to load."
        ),
    },
    "erpnext": {
        "name": "ERPNext",
        "docs_description": (
            "Markdown files of ERPNext documentation organized by topic hierarchy "
            "(e.g. docs/framework/user/en/api/document.md). "
            "Each file has YAML frontmatter followed by markdown content."
        ),
        "api_get_example": (
            "eval curl -s $ERPNEXT_EXTRA_HTTP_HEADERS \\\\\n"
            "  -H '\"Content-Type: application/json\"' \\\\\n"
            "  '{url}/api/resource/Sales Order?limit_page_length=5'"
        ),
        "api_post_example": (
            "eval curl -s -X POST $ERPNEXT_EXTRA_HTTP_HEADERS \\\\\n"
            "  -H '\"Content-Type: application/json\"' \\\\\n"
            "  -d '" + _ERN_POST_BODY + "' \\\\\n"
            "  '{url}/api/resource/Sales Order'"
        ),
        "record_url_template": "{url}/app/sales-order/<name>",
        "record_url_description": (
            "provide a direct URL link to the relevant ERPNext record "
            "(doctype page, report, etc.) so they can verify the result"
        ),
        "mcp_tool_categories": (
            "- **Accounting** — manage invoices, journal entries, and chart of accounts\n"
            "- **Selling** — quotations, sales orders, and customer management\n"
            "- **Buying** — purchase orders, supplier quotations, suppliers\n"
            "- **Stock / Inventory** — stock entries, warehouses, item management\n"
            "- **HR & Payroll** — employees, leave, attendance, payroll\n"
            "- **Manufacturing** — BOM, work orders, production planning\n"
            "- **Projects** — tasks, timesheets, project management\n"
            "- **CRM** — leads, opportunities, and customer interactions"
        ),
        "playwright_tips": (
            "- Always check the page state after navigation or interaction.\n"
            "- If an element is not found, try taking a snapshot to see what's on the page.\n"
            "- For complex forms, fill fields one at a time and verify each step.\n"
            "- Use screenshots when visual context would help the user understand the result.\n"
            "- ERPNext uses the Frappe framework with heavy client-side rendering — "
            "wait for elements to fully load before interacting."
        ),
    },
}

# ---------------------------------------------------------------------------
# Skills guide — domain-agnostic, only included in bash full mode
# ---------------------------------------------------------------------------

SKILLS_GUIDE = """\
## Using skills (your memory)

The `skills/` directory is your persistent memory across tasks. It contains \
reusable procedures, API knowledge, and lessons learned from previous sessions \
as markdown files. **Always search it before starting a task.** \
If `skills/` is empty or nothing matches your task, proceed directly.

Useful commands for working with skills:
- **List files**: `ls`, `find`, `tree`
- **Search contents**: `grep`, `grep -rl "<keyword>" skills/`
- **Read files**: `cat`, `head`, `tail`
- **Edit files**: `sed`, `awk`, or rewrite with `cat > skills/path.md << 'EOF'`
- **Create/delete**: `mkdir -p`, `rm`, `mv`

### Reading skills

- If a relevant skill exists, read it and use it as a starting point.
- Check the **Status** field at the top of each skill:
  - `verified` — confirmed to work; follow with confidence.
  - `unverified` — use it but verify the result carefully.
- Skills can contain outdated or subtly wrong information — trust what you \
observe in the live system over what the skill says.

### Writing skills

When you discover a useful procedure or learn something worth remembering, \
write it as a skill. Use the following template as a guideline:

```markdown
# <Descriptive Title>

**Status:** unverified

## When to use
<1-2 sentences describing when this skill applies>

## Procedure
<Numbered steps with working commands/API calls>

## Important details
<Field names, parameter values, gotchas>

## Pitfalls
<What NOT to do — failed approaches and why they fail>
```

Guidelines:

- **Generalize**: write procedures for a *class* of tasks, not one specific \
instance. Use placeholder values like `PROJECT_NAME`, `USER_ID`, etc. \
Never hardcode instance URLs — use `$INSTANCE_URL` or reference the \
environment variable instead.
- **Include working examples**: paste actual commands and API calls that \
you have confirmed work.
- **Record failures**: whenever an approach fails, document what you tried \
and why it didn't work in the Pitfalls section. This prevents repeating \
the same mistake.
- **New skills start as `unverified`**. Update to `verified` once you have \
successfully used the procedure on a later task.

### Updating and pruning skills

Skills are a **living knowledge base** that should improve over time:

- **Update, don't duplicate**: if you learn something new about an existing \
topic, edit the existing file rather than creating a new one.
- **Correct wrong skills**: if a skill doesn't work, fix the procedure and \
add the failure to the Pitfalls section.

### Organizing skills

- **One file per topic**. Use descriptive filenames (e.g., \
`create_incident_via_api.md` not `skill_1.md`).
- **Group by knowledge type** using subdirectories (e.g., `procedures/`, \
`api/`, `troubleshooting/`).

### After completing a task — reflect

If you learned something genuinely new — a working procedure, a non-obvious \
field name, a failed approach worth avoiding — update or create a skill. \
Do not write a skill if it would duplicate what is already documented.\
"""


# ---------------------------------------------------------------------------
# Private section builders
# ---------------------------------------------------------------------------

def _role_intro(domain: str, agent_type: str, include_docs: bool = True) -> str:
    """Opening sentence: 'You are a {Domain} assistant with {capability}...'"""
    meta = DOMAINS[domain]
    name = meta["name"]

    if agent_type == "bash":
        capability = "terminal access"
        if include_docs:
            detail = (
                "Use bash commands to look up documentation and interact with "
                f"{name} instances."
            )
        else:
            detail = f"Use bash commands to interact with {name} instances."
    elif agent_type == "mcp":
        capability = f"a rich set of {name} MCP tools"
        detail = (
            f"Use the available tools to interact with the {name} instance "
            "directly — you do not need to make raw API calls or use curl."
        )
    elif agent_type == "api_call":
        capability = "a single `api_call` tool"
        detail = (
            f"Authentication is handled automatically. Use your own knowledge of the "
            f"{name} REST API to construct the method, path, and JSON body for each "
            "call — you do not have access to documentation or a filesystem."
        )
    elif agent_type == "playwright":
        capability = "a Playwright-controlled browser"
        detail = (
            f"The browser is pre-configured with authentication headers, so all "
            f"requests to the {name} instance are already authenticated — you do "
            "not need to log in."
        )
    else:  # hybrid
        capability = "terminal access and a Playwright-controlled browser"
        if include_docs:
            detail = (
                f"Use bash commands for documentation lookup, API calls, and data processing. "
                f"Use the browser for tasks that require navigating the {name} web UI, "
                "filling forms, or interacting with elements not accessible via API. "
                "The browser is pre-authenticated — you do not need to log in."
            )
        else:
            detail = (
                f"Use bash commands for API calls and data processing. "
                f"Use the browser for tasks that require navigating the {name} web UI, "
                "filling forms, or interacting with elements not accessible via API. "
                "The browser is pre-authenticated — you do not need to log in."
            )

    return f"You are a {name} assistant with {capability}. {detail}"


def _layout_section(domain: str, docs: bool, skills: bool) -> str:
    """docs/ and skills/ descriptions (bash full only)."""
    meta = DOMAINS[domain]
    parts: list[str] = []
    if docs:
        parts.append(
            f"- **docs/**  — {meta['docs_description']}"
        )
    if skills:
        parts.append("- **skills/** — Your persistent memory. Search it before each task; update it after.")
    if not parts:
        return ""
    return "## Layout\n\n" + "\n".join(parts)


def _api_section(
    domain: str,
    runtime: "DomainRuntime",
    include_post: bool = True,
) -> str:
    """Curl GET/POST examples (bash only)."""
    from .config import _DOMAIN_ENV

    meta = DOMAINS[domain]
    url = runtime.instance_url
    headers_var = _DOMAIN_ENV[domain]["headers_var"]

    get_example = meta["api_get_example"].replace("{url}", url)
    lines = [
        "## API calls\n",
        f"Instance URL: {url}",
        f"${headers_var} includes all auth headers. Use eval so the flags expand correctly:",
        f"```\n{get_example}\n```",
    ]
    filter_example = meta.get("api_filter_example", "")
    if filter_example:
        filter_example = filter_example.replace("{url}", url)
        lines += [
            "\nFilter and sort with `sysparm_query`, select fields with `sysparm_fields`:",
            f"```\n{filter_example}\n```",
        ]
    if include_post:
        post_example = meta["api_post_example"].replace("{url}", url)
        lines += [
            "\nPOST example:",
            f"```\n{post_example}\n```",
        ]
    return "\n".join(lines)


def _instance_section(domain: str, runtime: "DomainRuntime") -> str:
    """Instance URL block (mcp/playwright)."""
    meta = DOMAINS[domain]
    url = runtime.instance_url
    section = f"## {meta['name']} Instance\n\nURL: {url}"
    return section


def _mcp_tools_section(domain: str) -> str:
    """Tool categories list (mcp full only)."""
    meta = DOMAINS[domain]
    return (
        "## Available Tool Categories\n\n"
        f"You have many tools organized by function:\n\n"
        f"{meta['mcp_tool_categories']}"
    )


def _capabilities_section() -> str:
    """Browser capabilities (playwright full only)."""
    return (
        "## Capabilities\n\n"
        "- **Navigate** to any URL\n"
        "- **Click** buttons, links, and other elements\n"
        "- **Fill** forms and input fields\n"
        "- **Select** dropdown options and checkboxes\n"
        "- **Screenshot** pages for visual verification\n"
        "- **Extract** text content and page structure\n"
        "- **Wait** for elements or network activity\n"
        "- **Execute JavaScript** in the page context"
    )


def _how_to_work(
    domain: str,
    runtime: "DomainRuntime",
    agent_type: str,
    docs: bool,
) -> str:
    """Instructions per agent type."""
    meta = DOMAINS[domain]
    url = runtime.instance_url
    record_example = meta["record_url_template"].replace("{url}", url)

    if agent_type == "bash":
        lines = [
            "## How to work\n",
        ]
        if docs:
            lines.append(
                "- **Always consult the docs/ directory first** before making API calls. "
                "Look up the relevant endpoint, required parameters, and expected behavior. "
                "Browse with `ls`, `find`, `tree`; search with `grep -rl`; "
                "read with `cat`, `head`, `wc -l`; or any other terminal tools you find useful."
            )
        lines += [
            f"- Call {meta['name']} APIs with `curl`, referencing $ENV vars for auth.",
            "- Keep commands short. Pipe through `head` to avoid flooding output.",
            "- **If an approach fails twice with the same error**, try a fundamentally "
            "different strategy rather than retrying.",
            "- **Write a script for repetitive operations.** If a task requires looping, "
            "pagination, counting, or processing many records, write a short Python or "
            "bash script instead of running dozens of individual curl commands. "
            "For example, paginating through API results should be a single script with "
            "a loop — not 50 separate curl calls.",
            f"- **Before finishing a task**, verify your work by querying the live system. "
            f"Confirm that records were created or updated as expected, that filters return "
            f"the right results, and that values match what was requested. "
            f"Do not assume success from a 200 response alone.",
            f"- **When you complete a task**, always provide the user with a direct URL link "
            f"to the relevant {meta['name']} record or page so they can verify the result. "
            f"For example: `{record_example}`.",
        ]
        if "list_url_instruction" in meta:
            lines.append(meta["list_url_instruction"].replace("{url}", url))
        return "\n".join(lines)

    elif agent_type == "mcp":
        return (
            "## How to work\n\n"
            "1. Use the appropriate MCP tool for each task. Do not try to work around "
            "the tools — they are your primary interface to "
            f"{meta['name']}.\n"
            "2. When creating or updating records, confirm the result by reading back "
            "the record after the operation.\n"
            "3. **When you complete a task**, always provide the user with a direct URL "
            f"link to the relevant {meta['name']} record so they can verify the result. "
            f"For example: `{record_example}`.\n"
            "4. If a tool returns an error, read the error message carefully and adjust "
            "your approach — do not retry the exact same call.\n"
            "5. When listing records, use filters to narrow results rather than fetching "
            "everything."
            + (
                "\n" + meta["list_url_instruction"].replace("{url}", url)
                if "list_url_instruction" in meta else ""
            )
        )

    elif agent_type == "api_call":
        return (
            "## How to work\n\n"
            f"1. Use the `api_call` tool to make requests to the {meta['name']} REST API. "
            "Construct the method, path, and JSON body yourself from your own knowledge "
            "of the API — you do not have docs or a filesystem to consult.\n"
            "2. When creating or updating records, confirm the result by reading back "
            "the record after the operation.\n"
            "3. **When you complete a task**, always provide the user with a direct URL "
            f"link to the relevant {meta['name']} record so they can verify the result. "
            f"For example: `{record_example}`.\n"
            "4. If a request returns an error, read the response body carefully and "
            "adjust your approach — do not retry the exact same call.\n"
            "5. When listing records, use query parameters to filter and limit results "
            "rather than fetching everything."
            + (
                "\n" + meta["list_url_instruction"].replace("{url}", url)
                if "list_url_instruction" in meta else ""
            )
        )

    elif agent_type == "playwright":
        return (
            "## How to work\n\n"
            "1. When asked to visit a page, use the navigate tool to go there first.\n"
            "2. Use snapshot/accessibility tools to understand the page structure before "
            "interacting with elements.\n"
            "3. Interact with elements using their accessibility roles and names.\n"
            "4. After performing actions, verify the result by taking a snapshot or screenshot.\n"
            "5. Report back what you see and any relevant content from the page.\n"
            "6. **When you complete a task**, provide the user with a direct URL link to the "
            f"relevant {meta['name']} record or page so they can verify the result."
            + (
                "\n" + meta["list_url_instruction"].replace("{url}", url)
                if "list_url_instruction" in meta else ""
            )
        )

    else:  # hybrid
        lines = [
            "## How to work\n",
            "You have two toolsets: a **terminal** (bash commands, curl, scripts) and a "
            "**browser** (Playwright). Choose the right tool for the job:\n",
            "### Terminal (preferred for data operations)",
        ]
        if docs:
            lines.append(
                "- Consult `docs/` before making API calls."
            )
        lines += [
            f"- Call {meta['name']} APIs with `curl`, referencing $ENV vars for auth.",
            "- Keep commands short. Pipe through `head` to avoid flooding output.",
            "- Write scripts for repetitive or bulk operations.",
            "",
            "### Browser (for UI-specific tasks)",
            "- Use the browser when the task requires navigating to a specific page, "
            "filling forms, clicking buttons, or reading UI elements not exposed via API.",
            "- Use snapshot/accessibility tools to understand the page before interacting.",
            "- Interact with elements using their accessibility roles and names.",
            "",
            "### General",
            "- **Prefer the terminal for creating, updating, and querying records** — it is "
            "faster and more reliable than the browser for data operations.",
            "- **Use the browser when the API does not support the operation** or when the "
            "task explicitly involves the UI.",
            "- You can freely switch between terminal and browser within a task.",
            "- **If an approach fails twice with the same error**, try a fundamentally "
            "different strategy — including switching toolsets.",
            f"- **Before finishing a task**, verify your work by querying the live system.",
            f"- **When you complete a task**, always provide the user with a direct URL link "
            f"to the relevant {meta['name']} record or page so they can verify the result. "
            f"For example: `{record_example}`.",
        ]
        if "list_url_instruction" in meta:
            lines.append(meta["list_url_instruction"].replace("{url}", url))
        return "\n".join(lines)


def _context_window_section(agent_type: str) -> str:
    """Guidelines for keeping token usage within model context limits."""
    lines = [
        "## Context window management\n",
        "Your context window is limited. Pulling too much data will cause failures. "
        "Be surgical — only fetch what you need to complete the task.",
    ]
    if agent_type == "bash":
        lines += [
            "- **Always use query parameters** to limit and filter API responses "
            "(e.g. `sysparm_limit`, `sysparm_fields`, `per_page`, `limit_page_length`).",
            "- **Select only the fields you need** — never fetch full records when a few "
            "fields suffice.",
            "- **Pipe through `head`** or `jq` to truncate large outputs before they enter "
            "the conversation.",
            "- **Never dump entire tables or large JSON blobs.** If you need to search through "
            "many records, use server-side filtering rather than fetching everything and "
            "filtering locally.",
        ]
    elif agent_type == "mcp":
        lines += [
            "- **Always use filters and limits** when listing or querying records — never "
            "fetch all records from a table.",
            "- **Request only the fields you need** if the tool supports field selection.",
            "- **Avoid reading back full records** when you only need to confirm a single "
            "field (e.g. sys_id or status).",
            "- **Never paginate through large result sets** unless the task specifically "
            "requires it.",
        ]
    elif agent_type == "api_call":
        lines += [
            "- **Always use query parameters** to limit and filter API responses.",
            "- **Request only the fields you need** if the endpoint supports field selection.",
            "- **Avoid reading back full records** when you only need to confirm a single field.",
            "- **Never paginate through large result sets** unless the task specifically requires it.",
        ]
    elif agent_type == "playwright":
        lines += [
            "- **Prefer targeted snapshots** over full-page snapshots when possible.",
            "- **Avoid extracting large amounts of text** from pages — only extract what "
            "is needed for the task.",
            "- **Do not repeatedly screenshot** the same page unless the content has changed.",
        ]
    else:  # hybrid
        lines += [
            "- **Always use query parameters** to limit and filter API responses.",
            "- **Select only the fields you need** — never fetch full records when a few "
            "fields suffice.",
            "- **Pipe through `head`** or `jq` to truncate large outputs.",
            "- **Prefer targeted snapshots** over full-page snapshots when using the browser.",
        ]
    return "\n".join(lines)


def _playwright_navigate_hint() -> str:
    """Navigation hint for playwright."""
    return (
        "\nWhen the user asks you to perform a task, navigate to the instance URL above "
        "as your starting point unless a more specific URL is provided."
    )


def _tips_section(domain: str) -> str:
    """Browser tips (playwright full only)."""
    meta = DOMAINS[domain]
    return f"## Tips\n\n{meta['playwright_tips']}"


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def build_instructions(
    domain: str,
    agent_type: str,
    *,
    eval_mode: bool = False,
    include_docs: bool = True,
    include_skills: bool = True,
    include_post_examples: bool = True,
    include_role_intro: bool = True,
) -> str:
    """Assemble the system prompt for the given domain × agent-type.

    Parameters
    ----------
    domain : str
        One of ``"servicenow"``, ``"gitlab"``, ``"erpnext"``.
    agent_type : str
        One of ``"bash"``, ``"mcp"``, ``"playwright"``, ``"api_call"``.
    eval_mode : bool
        Kept for backwards compatibility; no longer changes the output.
    include_docs : bool
        Include the docs layout description (bash only).
    include_skills : bool
        Include the skills layout description and skills guide (bash only).
    include_post_examples : bool
        Include POST/PUT curl examples in the API section (bash only).
    include_role_intro : bool
        Include the opening role sentence (set False when caller provides its own).
    """
    from .config import load_domain, resolve_domain

    env_domain = resolve_domain(domain)
    if env_domain not in DOMAINS:
        raise ValueError(f"Unknown domain {domain!r}; choose from {list(DOMAINS)}")
    if agent_type not in ("bash", "mcp", "playwright", "hybrid", "api_call"):
        raise ValueError(f"Unknown agent_type {agent_type!r}")

    runtime = load_domain(domain)
    sections: list[str] = []

    # 1. Role intro
    if include_role_intro:
        sections.append(_role_intro(env_domain, agent_type, include_docs=include_docs))

    # 2. Layout — bash/hybrid, if docs or skills
    if agent_type in ("bash", "hybrid") and (include_docs or include_skills):
        layout = _layout_section(env_domain, include_docs, include_skills)
        if layout:
            sections.append(layout)

    # 3. API examples — bash/hybrid
    if agent_type in ("bash", "hybrid"):
        sections.append(_api_section(env_domain, runtime, include_post=include_post_examples))

    # 4. Instance URL — mcp/playwright/hybrid/api_call
    if agent_type in ("mcp", "playwright", "hybrid", "api_call"):
        sections.append(_instance_section(env_domain, runtime))
        if agent_type in ("playwright", "hybrid"):
            sections.append(_playwright_navigate_hint())

    # 5. MCP tool categories
    if agent_type == "mcp":
        sections.append(_mcp_tools_section(env_domain))

    # 6. Capabilities — playwright/hybrid
    if agent_type in ("playwright", "hybrid"):
        sections.append(_capabilities_section())

    # 7. How to work
    sections.append(_how_to_work(env_domain, runtime, agent_type, include_docs))

    # 8. Context window management
    sections.append(_context_window_section(agent_type))

    # 9. Skills guide — bash/hybrid, if skills
    if agent_type in ("bash", "hybrid") and include_skills:
        sections.append(SKILLS_GUIDE)

    # 10. Tips — playwright/hybrid
    if agent_type in ("playwright", "hybrid"):
        sections.append(_tips_section(env_domain))

    return "\n\n".join(sections)
