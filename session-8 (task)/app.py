"""Interactive CLI entrypoint for the Business Multi-Agent Assistant."""

import argparse
import sys
import uuid
from pathlib import Path

from src.llm import create_supervisor_agent, run_supervisor

try:
    from rich.console import Console
    from rich.markdown import Markdown
    from rich.panel import Panel

    _CONSOLE = Console()
    HAS_RICH = True
except ImportError:
    _CONSOLE = None
    HAS_RICH = False


HELP_TEXT = """
Commands:
  /help   Show this help message
  /files  List available files in knowledge/ and current directory
  /new    Start a new conversation thread
  /exit   Quit the application

Example Prompts:
  - "Calculate annual income for $18,500/mo revenue, $9,200/mo expenses, 15% tax, 12% growth."
  - "Analyze knowledge/inventory_and_purchasing_sop.md and evaluate reorder for SKU-104 (stock 12, reorder 20, sales 3/day)."
  - "Search recent e-commerce return rate benchmarks and tell me what we should do vs avoid."
  - "Compare two marketing channels using ROI and a weighted decision matrix."
"""


def _print_info(msg: str) -> None:
    if HAS_RICH:
        _CONSOLE.print(msg)
    else:
        print(msg)


def _print_answer(answer: str, agents_used: list[str]) -> None:
    if agents_used:
        tag = ", ".join(agents_used)
        if HAS_RICH:
            _CONSOLE.print(f"[dim]Agents consulted: {tag}[/dim]")
        else:
            print(f"[Agents consulted: {tag}]")

    if HAS_RICH:
        _CONSOLE.print(Panel(Markdown(answer), title="Business Assistant", border_style="cyan"))
    else:
        print("\n=== Business Assistant ===")
        print(answer)
        print("==========================\n")


def _list_project_files() -> None:
    root = Path(__file__).resolve().parent
    files = []
    for p in sorted(root.rglob("*")):
        if any(part.startswith(".") or part == "__pycache__" for part in p.parts):
            continue
        if p.is_file():
            files.append(str(p.relative_to(root)))
    _print_info("Project files:\n" + "\n".join(f"  - {f}" for f in files))


def main() -> int:
    parser = argparse.ArgumentParser(description="Business Multi-Agent Assistant (Ollama qwen3.5:2b)")
    parser.add_argument("-q", "--query", type=str, help="Run a single query and exit.")
    parser.add_argument("--thread", type=str, default=None, help="Conversation thread ID.")
    args = parser.parse_args()

    try:
        supervisor = create_supervisor_agent()
    except Exception as exc:
        print(f"Failed to initialize supervisor agent: {exc}")
        return 1

    thread_id = args.thread or str(uuid.uuid4())[:8]

    if args.query:
        try:
            answer, used = run_supervisor(args.query, thread_id=thread_id, supervisor=supervisor)
            _print_answer(answer, used)
            return 0
        except Exception as exc:
            print(f"Error running query (is Ollama running with qwen3.5:2b?): {exc}")
            return 1

    _print_info(
        "Business Multi-Agent Assistant (Model: qwen3.5:2b via Ollama)\n"
        "Type your business question, or /help for commands."
    )

    while True:
        try:
            user_input = input("\nYou > ").strip()
        except (EOFError, KeyboardInterrupt):
            _print_info("\nGoodbye!")
            break

        if not user_input:
            continue

        cmd = user_input.lower()
        if cmd in {"/exit", "/quit", "exit", "quit"}:
            _print_info("Goodbye!")
            break
        if cmd == "/help":
            _print_info(HELP_TEXT)
            continue
        if cmd == "/files":
            _list_project_files()
            continue
        if cmd == "/new":
            thread_id = str(uuid.uuid4())[:8]
            _print_info(f"Started new conversation thread: {thread_id}")
            continue

        try:
            answer, used = run_supervisor(user_input, thread_id=thread_id, supervisor=supervisor)
            _print_answer(answer, used)
        except Exception as exc:
            _print_info(
                f"Execution error: {exc}\n"
                "Make sure Ollama is running (`ollama serve`) and the model is pulled (`ollama pull qwen3.5:2b`)."
            )

    return 0


if __name__ == "__main__":
    sys.exit(main())
