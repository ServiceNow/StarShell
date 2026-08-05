"""Shared async REPL loop for interactive agent sessions."""

import json
import sys

from agents import Agent, Runner
from openai.types.responses import ResponseTextDeltaEvent

from .agents import _handle_max_turns


async def run_repl(agent: Agent, banner: str = "StarShell"):
    """Interactive REPL with streaming output for any agent."""
    print(f"{banner} (type 'quit' to exit)")
    print("-" * 40)

    history = []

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

        if history:
            messages = history + [{"role": "user", "content": user_input}]
        else:
            messages = user_input

        result = Runner.run_streamed(
            agent, messages, max_turns=100,
            error_handlers={"max_turns": _handle_max_turns},
        )

        print()
        async for event in result.stream_events():
            # Stream text tokens as they arrive
            if event.type == "raw_response_event" and isinstance(event.data, ResponseTextDeltaEvent):
                sys.stdout.write(event.data.delta)
                sys.stdout.flush()
                continue

            if event.type != "run_item_stream_event":
                continue

            item = event.item

            if item.type == "tool_call_item":
                tool_name = getattr(item.raw_item, "name", "tool")
                try:
                    args = json.loads(item.raw_item.arguments)
                except (json.JSONDecodeError, TypeError):
                    args = {}

                if tool_name == "terminal" and "command" in args:
                    print(f"\n[terminal] $ {args['command']}")
                else:
                    print(f"\n[{tool_name}] {json.dumps(args)}")

            elif item.type == "tool_call_output_item":
                output = getattr(item, "output", "") or ""
                # Show a compact preview of tool output
                lines = output.strip().splitlines()
                if len(lines) > 10:
                    preview = "\n".join(lines[:10]) + f"\n... ({len(lines)} lines total)"
                else:
                    preview = output.strip()
                if preview:
                    print(preview)

        print()
        history = result.to_input_list()
