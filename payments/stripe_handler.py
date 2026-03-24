"""
Stripe payment processing — webhook handler and payment intent creation.
"""
import json
import logging
from pathlib import Path

from config.settings import settings

logger = logging.getLogger(__name__)

REVENUE_LOG = Path("./data/revenue_log.json")
if not REVENUE_LOG.exists():
    REVENUE_LOG.write_text('{"total_stripe": 0, "events": []}')


def _load_revenue() -> dict:
    return json.loads(REVENUE_LOG.read_text())


def _save_revenue(data: dict) -> None:
    REVENUE_LOG.write_text(json.dumps(data, indent=2))


def get_stripe_client():
    if not settings.stripe_secret_key:
        raise RuntimeError("STRIPE_SECRET_KEY not configured")
    import stripe
    stripe.api_key = settings.stripe_secret_key
    return stripe


def create_payment_link(product_name: str, price_cents: int, product_id: str = "") -> str:
    """Create a Stripe payment link for a product."""
    try:
        stripe = get_stripe_client()
        session = stripe.checkout.Session.create(
            mode="payment",
            line_items=[{
                "price_data": {
                    "currency": "usd",
                    "product_data": {"name": product_name},
                    "unit_amount": price_cents,
                },
                "quantity": 1,
            }],
            success_url=f"{settings.web_base_url}/purchase/success?session_id={{CHECKOUT_SESSION_ID}}",
            cancel_url=f"{settings.web_base_url}/purchase/cancel",
            metadata={"product_id": product_id},
        )
        return session.url
    except Exception as e:
        logger.error(f"Stripe payment link error: {e}")
        return ""


def create_subscription_link(creator_email: str, creator_id: str = "") -> str:
    """Create a $20/month subscription for marketplace creators."""
    try:
        stripe = get_stripe_client()
        session = stripe.checkout.Session.create(
            mode="subscription",
            customer_email=creator_email,
            line_items=[{
                "price_data": {
                    "currency": "usd",
                    "product_data": {"name": "Marketplace Creator Subscription"},
                    "unit_amount": 2000,  # $20.00
                    "recurring": {"interval": "month"},
                },
                "quantity": 1,
            }],
            success_url=f"{settings.web_base_url}/marketplace/creator/success",
            cancel_url=f"{settings.web_base_url}/marketplace/creator",
            metadata={"creator_id": creator_id},
        )
        return session.url
    except Exception as e:
        logger.error(f"Stripe subscription link error: {e}")
        return ""


def handle_webhook(payload: bytes, sig_header: str) -> dict:
    """Process a Stripe webhook event."""
    if not settings.stripe_webhook_secret:
        return {"error": "Webhook secret not configured"}

    try:
        stripe = get_stripe_client()
        event = stripe.Webhook.construct_event(
            payload, sig_header, settings.stripe_webhook_secret
        )
    except Exception as e:
        return {"error": str(e)}

    event_type = event["type"]
    logger.info(f"Stripe webhook: {event_type}")

    if event_type == "checkout.session.completed":
        session = event["data"]["object"]
        amount = session.get("amount_total", 0) / 100
        product_id = session.get("metadata", {}).get("product_id", "")
        creator_id = session.get("metadata", {}).get("creator_id", "")
        customer_email = session.get("customer_details", {}).get("email", "")

        # Log revenue
        revenue = _load_revenue()
        revenue["total_stripe"] = revenue.get("total_stripe", 0) + amount
        if "events" not in revenue:
            revenue["events"] = []
        revenue["events"].append({
            "type": "purchase",
            "amount": amount,
            "product_id": product_id,
            "customer_email": customer_email,
            "stripe_session_id": session["id"],
        })
        _save_revenue(revenue)

        # Update product/marketplace records
        if product_id:
            try:
                from products.catalog import record_sale
                record_sale(product_id, customer_email, amount, session["id"])
            except Exception as e:
                logger.warning(f"Product record_sale failed: {e}")

        if creator_id and session.get("mode") == "subscription":
            try:
                from marketplace.clawmart import activate_creator_subscription
                activate_creator_subscription(creator_id)
            except Exception as e:
                logger.warning(f"Creator subscription activation failed: {e}")

        return {"status": "processed", "amount": amount}

    elif event_type == "invoice.payment_succeeded":
        invoice = event["data"]["object"]
        amount = invoice.get("amount_paid", 0) / 100
        revenue = _load_revenue()
        revenue["total_stripe"] = revenue.get("total_stripe", 0) + amount
        if "events" not in revenue:
            revenue["events"] = []
        revenue["events"].append({
            "type": "subscription_renewal",
            "amount": amount,
        })
        _save_revenue(revenue)
        return {"status": "processed", "amount": amount}

    return {"status": "ignored", "event_type": event_type}


def get_total_revenue() -> float:
    return _load_revenue().get("total_stripe", 0.0)
