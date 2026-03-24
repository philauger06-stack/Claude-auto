"""
Remy — Sales lead qualification and outreach sub-agent.
Qualifies inbound leads, drafts outreach messages, manages B2B pipeline.
"""
import json
from datetime import date
from pathlib import Path

import anthropic

from config.settings import settings
from agent import memory

client = anthropic.Anthropic(api_key=settings.anthropic_api_key)

LEADS_FILE = Path("./data/marketplace/leads.json")

REMY_SYSTEM = """You are Remy, a sales specialist for {company}.

Your job:
1. Qualify inbound leads for B2B agent builds
2. Draft personalized outreach messages
3. Score leads (1-10) based on fit and intent
4. Identify upsell opportunities for existing customers

## Our B2B Service
- **Custom AI Agent Build**: $2,000 setup + $500/month maintenance
- Target: Businesses wanting to replace knowledge-worker roles with AI
- Best fits: Customer support teams, content teams, data entry, research

## Qualification Criteria (score each 1-10)
- Budget: Can they afford $2k+/month ongoing?
- Pain: Do they have a clear, repetitive knowledge-work problem?
- Urgency: Are they actively looking to solve it now?
- Fit: Is their use case achievable with current AI?

## Outreach Tone
Professional but conversational. Lead with their specific pain point, not our product.

Current pipeline:
{pipeline}
"""


def qualify_lead(lead_info: str, contact_name: str = "", company: str = "") -> dict:
    """
    Qualify a B2B lead and draft an outreach message.
    Returns: {score: int, qualification: str, outreach_draft: str, next_action: str}
    """
    pipeline = _load_pipeline_summary()

    response = client.messages.create(
        model="claude-opus-4-6",
        max_tokens=2000,
        system=REMY_SYSTEM.format(
            company=settings.agent_company,
            pipeline=pipeline,
        ),
        messages=[{
            "role": "user",
            "content": f"""Qualify this lead and draft an outreach message:

Contact: {contact_name or 'Unknown'}
Company: {company or 'Unknown'}
Info: {lead_info}

Respond in JSON:
{{
  "score": <1-10>,
  "qualification_summary": "<2-3 sentences on fit>",
  "key_pain_point": "<their main problem>",
  "outreach_draft": "<personalized email draft>",
  "next_action": "<what to do next>",
  "estimated_deal_value": <monthly recurring $>
}}"""
        }],
    )

    text = next((b.text for b in response.content if hasattr(b, "text")), "{}")
    try:
        # Extract JSON from response
        import re
        json_match = re.search(r'\{.*\}', text, re.DOTALL)
        result = json.loads(json_match.group()) if json_match else {"score": 0, "qualification_summary": text}
    except Exception:
        result = {"score": 0, "qualification_summary": text}

    # Save lead to pipeline
    _save_lead({
        "contact": contact_name,
        "company": company,
        "info": lead_info,
        "date": date.today().isoformat(),
        **result,
    })

    memory.append_daily_note(
        f"Remy qualified lead: {company or contact_name} - Score: {result.get('score', '?')}/10"
    )

    return result


def get_pipeline_report() -> str:
    """Generate a pipeline summary report."""
    leads = _load_leads()
    if not leads:
        return "No leads in pipeline yet."

    total_value = sum(l.get("estimated_deal_value", 0) for l in leads)
    high_score = [l for l in leads if l.get("score", 0) >= 7]

    return (
        f"Pipeline: {len(leads)} leads | "
        f"{len(high_score)} high-score (7+) | "
        f"Total potential MRR: ${total_value:,.0f}"
    )


def _load_leads() -> list:
    if LEADS_FILE.exists():
        return json.loads(LEADS_FILE.read_text())
    return []


def _save_lead(lead: dict) -> None:
    leads = _load_leads()
    leads.append(lead)
    LEADS_FILE.parent.mkdir(parents=True, exist_ok=True)
    LEADS_FILE.write_text(json.dumps(leads, indent=2))


def _load_pipeline_summary() -> str:
    leads = _load_leads()
    if not leads:
        return "Empty pipeline"
    recent = leads[-5:]
    return "\n".join(
        f"- {l.get('company', 'Unknown')} | Score: {l.get('score', '?')}/10 | {l.get('date', '')}"
        for l in recent
    )
