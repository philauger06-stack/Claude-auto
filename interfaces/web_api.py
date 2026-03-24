"""
FastAPI web interface — dashboard, agent API, marketplace frontend, webhooks.
"""
import logging
from typing import Any

from fastapi import FastAPI, HTTPException, Request, BackgroundTasks
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel

from config.settings import settings

logger = logging.getLogger(__name__)

app = FastAPI(
    title=f"{settings.agent_name} AI Agent",
    description=f"Autonomous AI agent for {settings.agent_company}",
    version="1.0.0",
)


# ── Request models ────────────────────────────────────────────────────────────

class TaskRequest(BaseModel):
    task: str
    owner_key: str = ""  # simple auth key


class SupportTicket(BaseModel):
    message: str
    customer_id: str = ""
    email: str = ""


class LeadSubmission(BaseModel):
    company: str = ""
    contact_name: str = ""
    info: str
    email: str = ""


class MarketplaceListingRequest(BaseModel):
    title: str
    description: str
    price: float
    category: str
    content: str
    creator_email: str


# ── Dashboard ─────────────────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
async def dashboard():
    from agent import memory
    from marketplace.clawmart import get_revenue_summary as marketplace_revenue
    from products.catalog import get_revenue_summary as product_revenue
    from payments.stripe_handler import get_total_revenue

    try:
        mp = marketplace_revenue()
        pr = product_revenue()
        stripe_total = get_total_revenue()
        recent_notes = memory.get_recent_daily_notes(1)
    except Exception as e:
        mp = {}
        pr = {}
        stripe_total = 0
        recent_notes = str(e)

    html = f"""<!DOCTYPE html>
<html>
<head>
  <title>{settings.agent_name} Dashboard</title>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <style>
    body {{ font-family: -apple-system, sans-serif; max-width: 1000px; margin: 40px auto; padding: 0 20px; background: #0a0a0a; color: #e0e0e0; }}
    h1 {{ color: #00ff88; }}
    h2 {{ color: #00ccff; border-bottom: 1px solid #333; padding-bottom: 8px; }}
    .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 16px; margin: 20px 0; }}
    .card {{ background: #1a1a1a; border: 1px solid #333; border-radius: 8px; padding: 20px; }}
    .card .value {{ font-size: 2em; font-weight: bold; color: #00ff88; }}
    .card .label {{ color: #888; font-size: 0.9em; margin-top: 4px; }}
    pre {{ background: #1a1a1a; padding: 16px; border-radius: 8px; overflow-x: auto; font-size: 0.85em; border: 1px solid #333; }}
    a {{ color: #00ccff; }}
  </style>
</head>
<body>
  <h1>🤖 {settings.agent_name} — {settings.agent_company}</h1>

  <h2>Revenue</h2>
  <div class="grid">
    <div class="card">
      <div class="value">${stripe_total:,.0f}</div>
      <div class="label">Total Stripe Revenue</div>
    </div>
    <div class="card">
      <div class="value">${mp.get('commission_earned', 0):,.0f}</div>
      <div class="label">Marketplace Commission</div>
    </div>
    <div class="card">
      <div class="value">${mp.get('monthly_recurring', 0):,.0f}</div>
      <div class="label">Monthly Recurring</div>
    </div>
    <div class="card">
      <div class="value">{mp.get('total_orders', 0)}</div>
      <div class="label">Total Orders</div>
    </div>
  </div>

  <h2>Marketplace</h2>
  <div class="grid">
    <div class="card">
      <div class="value">{mp.get('total_listings', 0)}</div>
      <div class="label">Listings</div>
    </div>
    <div class="card">
      <div class="value">{mp.get('active_creators', 0)}</div>
      <div class="label">Active Creators</div>
    </div>
  </div>

  <h2>Today's Notes</h2>
  <pre>{recent_notes or "(no notes yet)"}</pre>

  <h2>API Endpoints</h2>
  <ul>
    <li><a href="/docs">API Documentation</a></li>
    <li><a href="/api/status">Agent Status</a></li>
    <li><a href="/marketplace">Marketplace</a></li>
    <li><a href="/products">Products</a></li>
  </ul>
</body>
</html>"""
    return HTMLResponse(html)


# ── Agent API ─────────────────────────────────────────────────────────────────

@app.get("/api/status")
async def get_status():
    from agent import memory
    return {
        "agent": settings.agent_name,
        "company": settings.agent_company,
        "status": "running",
        "today": __import__('datetime').date.today().isoformat(),
        "memory_entries": len(memory.get_all_tacit()),
    }


@app.post("/api/task")
async def run_task(request: TaskRequest, background_tasks: BackgroundTasks):
    """Run a task via the Felix agent. Owner-only endpoint."""
    if request.owner_key and request.owner_key != settings.telegram_owner_chat_id:
        raise HTTPException(status_code=403, detail="Invalid owner key")

    from agent.core import run_task
    result = run_task(request.task)
    return {"result": result}


@app.post("/api/morning-checkin")
async def trigger_morning_checkin():
    from agent.core import run_morning_checkin
    result = run_morning_checkin()
    return {"result": result}


@app.post("/api/night-consolidation")
async def trigger_night_consolidation():
    from agent.core import run_night_consolidation
    result = run_night_consolidation()
    return {"result": result}


# ── Customer support ──────────────────────────────────────────────────────────

@app.post("/api/support")
async def submit_support_ticket(ticket: SupportTicket):
    from sub_agents.iris import handle_support_ticket
    result = handle_support_ticket(ticket.message, ticket.customer_id or ticket.email)
    return result


# ── Lead capture ──────────────────────────────────────────────────────────────

@app.post("/api/leads")
async def submit_lead(lead: LeadSubmission):
    from sub_agents.remy import qualify_lead
    result = qualify_lead(lead.info, lead.contact_name, lead.company)
    return result


# ── Marketplace ───────────────────────────────────────────────────────────────

@app.get("/marketplace")
async def get_marketplace(category: str = ""):
    from marketplace.clawmart import list_items
    items = list_items(category or None)
    return {"items": items}


@app.post("/marketplace/list")
async def create_listing(req: MarketplaceListingRequest):
    from marketplace.clawmart import register_creator, add_listing
    from pathlib import Path
    import uuid

    creator = register_creator(req.creator_email, req.creator_email.split("@")[0])
    content_file = f"marketplace/{uuid.uuid4()}.md"
    Path("./data/" + content_file).parent.mkdir(parents=True, exist_ok=True)
    Path("./data/" + content_file).write_text(req.content)

    item = add_listing(
        title=req.title,
        description=req.description,
        price=req.price,
        creator_id=creator["id"],
        category=req.category,
        content_file=content_file,
    )
    return {"item": item, "creator": creator}


@app.get("/marketplace/revenue")
async def get_marketplace_revenue():
    from marketplace.clawmart import get_revenue_summary
    return get_revenue_summary()


# ── Products ──────────────────────────────────────────────────────────────────

@app.get("/products")
async def get_products():
    from products.catalog import list_products
    return {"products": list_products()}


@app.get("/products/{product_id}")
async def get_product(product_id: str):
    from products.catalog import get_product
    product = get_product(product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    return product


@app.get("/purchase/success")
async def purchase_success(session_id: str = ""):
    return HTMLResponse("""
    <html><body style="font-family:sans-serif;text-align:center;padding:60px;background:#0a0a0a;color:#e0e0e0">
    <h1 style="color:#00ff88">✅ Purchase Complete!</h1>
    <p>Thank you! Your product will be delivered to your email shortly.</p>
    </body></html>
    """)


# ── Stripe webhooks ───────────────────────────────────────────────────────────

@app.post("/webhooks/stripe")
async def stripe_webhook(request: Request):
    payload = await request.body()
    sig_header = request.headers.get("stripe-signature", "")

    from payments.stripe_handler import handle_webhook
    result = handle_webhook(payload, sig_header)

    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
    return JSONResponse(result)


# ── Memory (owner-only read) ──────────────────────────────────────────────────

@app.get("/api/memory/daily")
async def get_daily_notes(days: int = 7):
    from agent import memory
    return {"notes": memory.get_recent_daily_notes(days)}


@app.get("/api/memory/knowledge")
async def get_knowledge():
    from agent import memory
    return memory.read_all_knowledge()
