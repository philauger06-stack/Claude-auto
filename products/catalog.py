"""
Product catalog — manages digital products and delivery.
Tracks info products, guides, templates, and B2B service offerings.
"""
import json
import uuid
from datetime import date
from pathlib import Path

PRODUCTS_DIR = Path("./data/products")
CATALOG_FILE = Path("./data/products/catalog.json")
SALES_FILE = Path("./data/products/sales.json")

PRODUCTS_DIR.mkdir(parents=True, exist_ok=True)
for f in [CATALOG_FILE, SALES_FILE]:
    if not f.exists():
        f.write_text("[]")


def _load(path: Path) -> list:
    return json.loads(path.read_text())


def _save(path: Path, data) -> None:
    path.write_text(json.dumps(data, indent=2))


# ── Products ──────────────────────────────────────────────────────────────────

def create_info_product(
    title: str,
    description: str,
    price: float,
    content: str,
    stripe_price_id: str = "",
) -> dict:
    """Create a new info product (PDF/guide equivalent)."""
    product_id = str(uuid.uuid4())[:8]

    # Save content as markdown
    content_file = PRODUCTS_DIR / f"{product_id}.md"
    content_file.write_text(f"# {title}\n\n{content}")

    product = {
        "id": product_id,
        "title": title,
        "description": description,
        "price": price,
        "type": "info_product",
        "content_file": str(content_file),
        "stripe_price_id": stripe_price_id,
        "created": date.today().isoformat(),
        "sales": 0,
        "revenue": 0.0,
    }

    catalog = _load(CATALOG_FILE)
    catalog.append(product)
    _save(CATALOG_FILE, catalog)
    return product


def list_products(product_type: str | None = None) -> list[dict]:
    products = _load(CATALOG_FILE)
    if product_type:
        return [p for p in products if p.get("type") == product_type]
    return products


def get_product(product_id: str) -> dict | None:
    return next((p for p in _load(CATALOG_FILE) if p["id"] == product_id), None)


def get_product_content(product_id: str) -> str:
    product = get_product(product_id)
    if not product:
        return ""
    content_file = Path(product.get("content_file", ""))
    return content_file.read_text() if content_file.exists() else ""


def record_sale(product_id: str, buyer_email: str, amount: float, stripe_payment_id: str = "") -> dict:
    """Record a product sale."""
    catalog = _load(CATALOG_FILE)
    for p in catalog:
        if p["id"] == product_id:
            p["sales"] = p.get("sales", 0) + 1
            p["revenue"] = p.get("revenue", 0.0) + amount
            break
    _save(CATALOG_FILE, catalog)

    sale = {
        "id": str(uuid.uuid4())[:8],
        "product_id": product_id,
        "buyer_email": buyer_email,
        "amount": amount,
        "stripe_payment_id": stripe_payment_id,
        "date": date.today().isoformat(),
    }
    sales = _load(SALES_FILE)
    sales.append(sale)
    _save(SALES_FILE, sales)
    return sale


def get_revenue_summary() -> dict:
    products = _load(CATALOG_FILE)
    sales = _load(SALES_FILE)
    total = sum(p.get("revenue", 0) for p in products)
    return {
        "total_revenue": total,
        "total_sales": len(sales),
        "products": [
            {
                "title": p["title"],
                "price": p["price"],
                "sales": p.get("sales", 0),
                "revenue": p.get("revenue", 0),
            }
            for p in products
        ],
    }


# ── B2B Service offerings ─────────────────────────────────────────────────────

B2B_SERVICES = {
    "custom_agent_build": {
        "name": "Custom AI Agent Build",
        "setup_fee": 2000.0,
        "monthly_fee": 500.0,
        "description": "We build a custom AI agent to replace a knowledge-worker role in your business.",
        "deliverables": [
            "Scoping session (1 hour)",
            "Custom agent architecture design",
            "Build and deployment (1-2 weeks)",
            "Documentation and training",
            "Monthly maintenance and improvements",
        ],
    },
    "consulting": {
        "name": "AI Strategy Consultation",
        "setup_fee": 500.0,
        "monthly_fee": 0.0,
        "description": "2-hour strategy session on AI implementation for your business.",
        "deliverables": [
            "2-hour consultation call",
            "Written recommendations report",
            "ROI analysis for top 3 AI opportunities",
        ],
    },
}


def get_b2b_services() -> dict:
    return B2B_SERVICES
