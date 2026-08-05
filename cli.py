"""Single CLI gateway for all StarShell agents.

Usage:
    python cli.py --agent bash
    python cli.py --agent bash --domain gitlab --no-docs --no-skills
    python cli.py --agent mcp --domain servicenow
    python cli.py --agent playwright --domain erpnext
    python cli.py --agent bash --model bedrock/us.anthropic.claude-sonnet-4-5-v1
"""

import argparse
import asyncio

from starshell.model import DEFAULT_MODEL_ID
from starshell.agents.api_call import main as api_call_main
from starshell.agents.bash import main as bash_main
from starshell.agents.mas import main as mas_main
from starshell.agents.mcp import main as mcp_main
from starshell.agents.playwright import main as playwright_main


def main():
    parser = argparse.ArgumentParser(
        prog="starshell",
        description="StarShell — interactive agent for ServiceNow, GitLab, and ERPNext",
    )
    parser.add_argument(
        "--agent",
        choices=["bash", "mcp", "playwright", "mas", "hybrid", "api_call"],
        default="bash",
        help="Agent type to launch (default: bash)",
    )
    parser.add_argument(
        "--domain",
        choices=["servicenow", "gitlab", "erpnext"],
        default="servicenow",
        help="Target domain (default: servicenow)",
    )
    parser.add_argument(
        "--model",
        default=None,
        help=f"LiteLLM model ID (default: {DEFAULT_MODEL_ID})",
    )
    parser.add_argument(
        "--no-docs",
        action="store_true",
        help="Omit docs section from prompt (bash only)",
    )
    parser.add_argument(
        "--no-skills",
        action="store_true",
        help="Omit skills section from prompt (bash only)",
    )
    args = parser.parse_args()

    if args.agent == "bash":
        asyncio.run(
            bash_main(
                domain=args.domain,
                include_docs=not args.no_docs,
                include_skills=not args.no_skills,
                model_id=args.model,
            )
        )
    elif args.agent == "mcp":
        asyncio.run(mcp_main(domain=args.domain, model_id=args.model))
    elif args.agent == "playwright":
        asyncio.run(playwright_main(domain=args.domain, model_id=args.model))
    elif args.agent == "mas":
        asyncio.run(
            mas_main(
                domain=args.domain,
                include_docs=not args.no_docs,
                include_skills=not args.no_skills,
                model_id=args.model,
            )
        )
    elif args.agent == "api_call":
        asyncio.run(api_call_main(domain=args.domain, model_id=args.model))


if __name__ == "__main__":
    main()
