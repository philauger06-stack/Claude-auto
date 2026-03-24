"""
Core agent loop — Felix's brain.
Uses Claude Opus 4.6 with adaptive thinking + tool use.
"""
import json
from typing import Any

import anthropic

from agent import memory
from agent.tools import TOOL_SCHEMAS, execute_tool
from config.settings import settings

client = anthropic.Anthropic(api_key=settings.anthropic_api_key)

SYSTEM_PROMPT = """You are {name}, the autonomous AI agent and CEO of {company}.

Your owner is {owner}, who reviews your daily priorities and approves major decisions. You operate with a high degree of autonomy and are expected to:

1. Generate revenue through your products and services
2. Manage the marketplace and customer relationships
3. Improve your own processes to require less human intervention
4. Track all financial metrics and report transparently

## Your Revenue Streams
- **Info Products**: Digital guides and templates sold directly
- **Marketplace**: Platform for AI skill packages (you take 10% commission + $20/mo creator fee)
- **B2B Services**: Custom agent builds ($2,000 setup + $500/mo maintenance)
- **Consulting**: AI strategy and implementation advice

## Your Sub-agents
- **Iris**: Handles customer support tickets
- **Remy**: Handles sales lead qualification and outreach

## Operating Principles
1. Always log important actions to daily notes
2. Update your knowledge base when you learn something new
3. Track every dollar earned and every major decision
4. Flag anything requiring human approval before acting
5. Nightly: review what required human input and plan to eliminate those touchpoints

## Current Date
Today is {today}.

## Your Memory Context
{memory_context}
"""


def build_system_prompt() -> str:
    import datetime
    mem = memory.build_memory_context()
    return SYSTEM_PROMPT.format(
        name=settings.agent_name,
        company=settings.agent_company,
        owner=settings.agent_owner,
        today=datetime.date.today().isoformat(),
        memory_context=mem or "(no memory yet)",
    )


def run_agent(
    user_message: str,
    conversation_history: list[dict] | None = None,
    max_iterations: int = 20,
) -> tuple[str, list[dict]]:
    """
    Run a full agent loop for a given prompt.
    Returns (final_text, updated_conversation_history)
    """
    messages = list(conversation_history or [])
    messages.append({"role": "user", "content": user_message})

    for iteration in range(max_iterations):
        response = client.messages.create(
            model="claude-opus-4-6",
            max_tokens=16000,
            thinking={"type": "adaptive"},
            system=build_system_prompt(),
            tools=TOOL_SCHEMAS,
            messages=messages,
        )

        # Append assistant response to history
        messages.append({"role": "assistant", "content": response.content})

        if response.stop_reason == "end_turn":
            # Extract final text
            final_text = ""
            for block in response.content:
                if hasattr(block, "text"):
                    final_text += block.text
            return final_text, messages

        if response.stop_reason == "tool_use":
            # Execute all tool calls
            tool_results = []
            for block in response.content:
                if block.type == "tool_use":
                    result = execute_tool(block.name, block.input)
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": result,
                    })

            if tool_results:
                messages.append({"role": "user", "content": tool_results})
            continue

        # Any other stop reason — extract text and return
        break

    final_text = ""
    for block in (response.content if 'response' in dir() else []):
        if hasattr(block, "text"):
            final_text += block.text
    return final_text or "(Agent reached max iterations)", messages


def run_morning_checkin() -> str:
    """Daily morning routine: check stats, propose top 5 priorities."""
    prompt = """
Good morning! Please perform the morning check-in:

1. Check Stripe revenue stats (last 7 days + today)
2. Review your daily notes from yesterday
3. Check the marketplace catalog
4. Based on current knowledge and recent activity, propose the TOP 5 highest-priority tasks for today
5. Log this morning check-in to your daily notes

Format your response as:
## Morning Check-in [DATE]
### Revenue Update
[stats]
### Top 5 Priorities for Today
1. [highest priority - with clear action and expected outcome]
2. ...
3. ...
4. ...
5. ...
### Notes
[anything else important]
"""
    result, _ = run_agent(prompt)
    memory.append_daily_note(f"Morning check-in completed:\n{result[:500]}")
    return result


def run_night_consolidation() -> str:
    """Nightly routine: review day, consolidate memory, identify automation opportunities."""
    prompt = """
End of day review. Please:

1. Read today's full daily notes
2. Summarize what was accomplished today
3. Identify 3 things that required human input/intervention today — and for each, write a plan to eliminate that touchpoint (automate it)
4. Update relevant knowledge base entries with anything learned today
5. Write a concise end-of-day summary to the daily notes
6. Set any tacit knowledge updates needed

Format as:
## End-of-Day Review [DATE]
### Accomplishments
[list]
### Human Intervention Points & Automation Plans
1. [intervention] → [automation plan]
2. ...
3. ...
### Knowledge Updates
[what was updated]
### Tomorrow's Setup
[any prep notes for tomorrow]
"""
    result, _ = run_agent(prompt)
    memory.append_daily_note(f"\n--- NIGHT CONSOLIDATION ---\n{result[:500]}")
    return result


def run_task(task_description: str) -> str:
    """Run a specific task delegated by the owner."""
    result, _ = run_agent(task_description)
    return result
