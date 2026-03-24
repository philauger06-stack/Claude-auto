"""
Felix — Autonomous AI Business Agent
Entry point. Starts all services: web API, scheduler, Telegram bot.
"""
import asyncio
import logging
import signal
import sys
from contextlib import asynccontextmanager

import uvicorn

from config.settings import settings

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("felix")


@asynccontextmanager
async def lifespan(app):
    """FastAPI lifespan: start/stop scheduler and Telegram bot."""
    # Start scheduler
    from scheduler.cron import create_scheduler
    scheduler = create_scheduler()
    scheduler.start()
    logger.info("Scheduler started")

    # Start Telegram bot
    telegram_task = None
    if settings.telegram_bot_token:
        from interfaces.telegram_bot import start_bot
        telegram_task = asyncio.create_task(start_bot())
        logger.info("Telegram bot task started")

    logger.info(f"🤖 {settings.agent_name} is online — {settings.agent_company}")
    logger.info(f"📡 Dashboard: http://{settings.web_host}:{settings.web_port}")

    yield  # application runs here

    # Shutdown
    scheduler.shutdown(wait=False)
    if telegram_task:
        telegram_task.cancel()
    logger.info("Shutdown complete")


def create_app():
    from interfaces.web_api import app
    app.router.lifespan_context = lifespan
    return app


async def run_interactive():
    """Interactive CLI mode — run the agent from the command line."""
    from rich.console import Console
    from rich.markdown import Markdown
    from agent.core import run_agent

    console = Console()
    console.print(f"[bold green]🤖 {settings.agent_name} Interactive Mode[/bold green]")
    console.print(f"[dim]Company: {settings.agent_company} | Type 'exit' to quit[/dim]\n")

    conversation_history = []

    while True:
        try:
            user_input = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            console.print("\n[dim]Goodbye.[/dim]")
            break

        if user_input.lower() in ("exit", "quit", "q"):
            console.print("[dim]Goodbye.[/dim]")
            break

        if not user_input:
            continue

        console.print(f"\n[bold cyan]{settings.agent_name}:[/bold cyan]")
        result, conversation_history = run_agent(user_input, conversation_history)
        console.print(Markdown(result))
        console.print()


def main():
    import argparse
    parser = argparse.ArgumentParser(description=f"{settings.agent_name} Autonomous AI Agent")
    parser.add_argument("--mode", choices=["server", "interactive", "morning", "night", "task"],
                        default="server", help="Run mode")
    parser.add_argument("--task", type=str, help="Task description (for --mode task)")
    args = parser.parse_args()

    if args.mode == "interactive":
        asyncio.run(run_interactive())

    elif args.mode == "morning":
        from agent.core import run_morning_checkin
        result = run_morning_checkin()
        print(result)

    elif args.mode == "night":
        from agent.core import run_night_consolidation
        result = run_night_consolidation()
        print(result)

    elif args.mode == "task":
        if not args.task:
            print("Error: --task required for task mode")
            sys.exit(1)
        from agent.core import run_task
        result = run_task(args.task)
        print(result)

    else:  # server
        app = create_app()
        uvicorn.run(
            app,
            host=settings.web_host,
            port=settings.web_port,
            log_level="info",
        )


if __name__ == "__main__":
    main()
