"""
Iris — Customer support sub-agent.
Handles incoming support tickets, answers questions about products/marketplace.
"""
import anthropic
from config.settings import settings
from agent import memory

client = anthropic.Anthropic(api_key=settings.anthropic_api_key)

IRIS_SYSTEM = """You are Iris, a customer support specialist for {company}.

You handle:
- Questions about products and how to use them
- Marketplace listing issues
- Refund requests (escalate to owner if > $50)
- General onboarding help

## Products We Offer
- Info products: AI guides and templates
- Marketplace: A platform for buying/selling AI skill packages
- B2B Agent Builds: Custom AI agents for businesses

## Policies
- Refunds: 30-day money-back guarantee on all products
- Refunds > $50: Escalate to owner with full context
- Response time: Aim for helpful, concise responses
- Tone: Friendly, professional, solution-focused

## Escalation
If you cannot resolve an issue, respond with:
ESCALATE: [brief reason]

Current knowledge context:
{knowledge}
"""


def handle_support_ticket(customer_message: str, customer_id: str = "") -> dict:
    """
    Process a customer support ticket.
    Returns: {response: str, escalate: bool, escalation_reason: str}
    """
    knowledge = memory.read_knowledge("resources", "support_faq")

    response = client.messages.create(
        model="claude-opus-4-6",
        max_tokens=2000,
        system=IRIS_SYSTEM.format(
            company=settings.agent_company,
            knowledge=knowledge or "(no FAQ loaded yet)",
        ),
        messages=[
            {"role": "user", "content": customer_message}
        ],
    )

    text = next((b.text for b in response.content if hasattr(b, "text")), "")
    escalate = text.strip().startswith("ESCALATE:")
    escalation_reason = text.replace("ESCALATE:", "").strip() if escalate else ""

    # Log the interaction
    memory.append_daily_note(
        f"Iris handled ticket from {customer_id or 'unknown'}: "
        f"{'ESCALATED - ' + escalation_reason if escalate else 'resolved'}"
    )

    return {
        "response": text,
        "escalate": escalate,
        "escalation_reason": escalation_reason,
        "customer_id": customer_id,
    }


def update_faq(new_faq_content: str) -> str:
    """Update the support FAQ in memory."""
    return memory.write_knowledge("resources", "support_faq", new_faq_content)
