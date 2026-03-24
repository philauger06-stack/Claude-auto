"""
Claw Mart — marketplace for AI skill packages (Markdown files).
Felix earns 10% commission on every sale + $20/mo creator subscription.
"""
import json
import uuid
from datetime import date, datetime
from pathlib import Path
from typing import Any

CATALOG_FILE = Path("./data/marketplace/catalog.json")
ORDERS_FILE = Path("./data/marketplace/orders.json")
CREATORS_FILE = Path("./data/marketplace/creators.json")
REVENUE_FILE = Path("./data/marketplace/revenue.json")

for f in [CATALOG_FILE, ORDERS_FILE, CREATORS_FILE, REVENUE_FILE]:
    f.parent.mkdir(parents=True, exist_ok=True)
    if not f.exists():
        f.write_text("[]" if f.name != "revenue.json" else '{"total": 0, "commission": 0, "subscriptions": 0, "transactions": []}')


def _load(path: Path) -> Any:
    return json.loads(path.read_text())


def _save(path: Path, data: Any) -> None:
    path.write_text(json.dumps(data, indent=2))


# ── Listings ──────────────────────────────────────────────────────────────────

def list_items(category: str | None = None) -> list[dict]:
    items = _load(CATALOG_FILE)
    if category:
        items = [i for i in items if i.get("category") == category]
    return items


def get_item(item_id: str) -> dict | None:
    return next((i for i in _load(CATALOG_FILE) if i["id"] == item_id), None)


def add_listing(
    title: str,
    description: str,
    price: float,
    creator_id: str,
    category: str,
    content_file: str,
) -> dict:
    item = {
        "id": str(uuid.uuid4())[:8],
        "title": title,
        "description": description,
        "price": price,
        "creator_id": creator_id,
        "category": category,
        "content_file": content_file,
        "created": date.today().isoformat(),
        "sales": 0,
    }
    catalog = _load(CATALOG_FILE)
    catalog.append(item)
    _save(CATALOG_FILE, catalog)
    return item


def remove_listing(item_id: str) -> bool:
    catalog = _load(CATALOG_FILE)
    new_catalog = [i for i in catalog if i["id"] != item_id]
    if len(new_catalog) == len(catalog):
        return False
    _save(CATALOG_FILE, new_catalog)
    return True


# ── Purchases ─────────────────────────────────────────────────────────────────

def process_purchase(item_id: str, buyer_email: str, stripe_payment_id: str = "") -> dict:
    """Record a purchase and calculate commission."""
    item = get_item(item_id)
    if not item:
        return {"error": f"Item {item_id} not found"}

    commission_rate = 0.10
    commission = round(item["price"] * commission_rate, 2)
    creator_payout = round(item["price"] - commission, 2)

    order = {
        "id": str(uuid.uuid4())[:8],
        "item_id": item_id,
        "item_title": item["title"],
        "buyer_email": buyer_email,
        "price": item["price"],
        "commission": commission,
        "creator_payout": creator_payout,
        "creator_id": item["creator_id"],
        "stripe_payment_id": stripe_payment_id,
        "timestamp": datetime.now().isoformat(),
    }

    # Save order
    orders = _load(ORDERS_FILE)
    orders.append(order)
    _save(ORDERS_FILE, orders)

    # Update item sales count
    catalog = _load(CATALOG_FILE)
    for i in catalog:
        if i["id"] == item_id:
            i["sales"] = i.get("sales", 0) + 1
    _save(CATALOG_FILE, catalog)

    # Update revenue
    revenue = _load(REVENUE_FILE)
    revenue["total"] = revenue.get("total", 0) + item["price"]
    revenue["commission"] = revenue.get("commission", 0) + commission
    if "transactions" not in revenue:
        revenue["transactions"] = []
    revenue["transactions"].append({
        "type": "commission",
        "amount": commission,
        "item": item["title"],
        "date": date.today().isoformat(),
    })
    _save(REVENUE_FILE, revenue)

    return order


# ── Creators ──────────────────────────────────────────────────────────────────

def register_creator(email: str, name: str) -> dict:
    creators = _load(CREATORS_FILE)
    existing = next((c for c in creators if c["email"] == email), None)
    if existing:
        return existing

    creator = {
        "id": str(uuid.uuid4())[:8],
        "email": email,
        "name": name,
        "joined": date.today().isoformat(),
        "subscription_active": False,
        "subscription_since": None,
        "total_sales": 0,
    }
    creators.append(creator)
    _save(CREATORS_FILE, creators)
    return creator


def activate_creator_subscription(creator_id: str) -> dict:
    creators = _load(CREATORS_FILE)
    revenue = _load(REVENUE_FILE)

    for c in creators:
        if c["id"] == creator_id:
            c["subscription_active"] = True
            c["subscription_since"] = date.today().isoformat()
            break

    _save(CREATORS_FILE, creators)

    # Record subscription revenue
    revenue["subscriptions"] = revenue.get("subscriptions", 0) + 20.0
    revenue["total"] = revenue.get("total", 0) + 20.0
    if "transactions" not in revenue:
        revenue["transactions"] = []
    revenue["transactions"].append({
        "type": "subscription",
        "amount": 20.0,
        "creator_id": creator_id,
        "date": date.today().isoformat(),
    })
    _save(REVENUE_FILE, revenue)

    return {"status": "activated", "fee": 20.0}


# ── Revenue reporting ─────────────────────────────────────────────────────────

def get_revenue_summary() -> dict:
    revenue = _load(REVENUE_FILE)
    orders = _load(ORDERS_FILE)
    creators = _load(CREATORS_FILE)
    catalog = _load(CATALOG_FILE)

    active_subscriptions = sum(1 for c in creators if c.get("subscription_active"))

    return {
        "total_revenue": revenue.get("total", 0),
        "commission_earned": revenue.get("commission", 0),
        "subscription_revenue": revenue.get("subscriptions", 0),
        "total_orders": len(orders),
        "active_creators": active_subscriptions,
        "total_listings": len(catalog),
        "monthly_recurring": active_subscriptions * 20.0,
    }
