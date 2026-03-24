"""
Tools available to the Felix agent.
Each tool is defined as a dict (Anthropic tool schema) + an executor function.
"""
import json
import subprocess
from datetime import date
from pathlib import Path
from typing import Any

import httpx

from agent import memory
from config.settings import settings


# ── Tool schemas ──────────────────────────────────────────────────────────────

TOOL_SCHEMAS = [
    {
        "name": "memory_write",
        "description": "Write to the agent's persistent memory. category must be one of: projects, areas, resources, archive, tacit, daily_note",
        "input_schema": {
            "type": "object",
            "properties": {
                "category": {"type": "string", "description": "projects | areas | resources | archive | tacit | daily_note"},
                "key": {"type": "string", "description": "Identifier/filename (not needed for daily_note)"},
                "content": {"type": "string", "description": "The content to store"},
            },
            "required": ["category", "content"],
        },
    },
    {
        "name": "memory_read",
        "description": "Read from agent memory. Pass category='all' to get full memory dump.",
        "input_schema": {
            "type": "object",
            "properties": {
                "category": {"type": "string"},
                "key": {"type": "string"},
            },
            "required": ["category"],
        },
    },
    {
        "name": "web_search",
        "description": "Search the web for information",
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
            },
            "required": ["query"],
        },
    },
    {
        "name": "web_fetch",
        "description": "Fetch the content of a URL",
        "input_schema": {
            "type": "object",
            "properties": {
                "url": {"type": "string"},
            },
            "required": ["url"],
        },
    },
    {
        "name": "run_code",
        "description": "Execute Python code and return stdout/stderr. Use for calculations, data processing, file generation.",
        "input_schema": {
            "type": "object",
            "properties": {
                "code": {"type": "string"},
            },
            "required": ["code"],
        },
    },
    {
        "name": "read_file",
        "description": "Read a file from the data directory",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Relative path under ./data/"},
            },
            "required": ["path"],
        },
    },
    {
        "name": "write_file",
        "description": "Write content to a file in the data directory",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Relative path under ./data/"},
                "content": {"type": "string"},
            },
            "required": ["path", "content"],
        },
    },
    {
        "name": "get_stripe_stats",
        "description": "Get recent Stripe revenue stats",
        "input_schema": {
            "type": "object",
            "properties": {
                "days": {"type": "integer", "description": "Number of past days to query", "default": 7},
            },
        },
    },
    {
        "name": "list_marketplace_items",
        "description": "List all items in the marketplace",
        "input_schema": {
            "type": "object",
            "properties": {},
        },
    },
    {
        "name": "create_product",
        "description": "Create a new digital product (info product / marketplace listing)",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string"},
                "description": {"type": "string"},
                "price": {"type": "number"},
                "content": {"type": "string", "description": "The product content (markdown)"},
                "product_type": {"type": "string", "description": "info_product | marketplace_listing"},
            },
            "required": ["name", "description", "price", "content", "product_type"],
        },
    },
]


# ── Tool executors ────────────────────────────────────────────────────────────

def execute_tool(name: str, tool_input: dict[str, Any]) -> str:
    try:
        if name == "memory_write":
            return _memory_write(**tool_input)
        elif name == "memory_read":
            return _memory_read(**tool_input)
        elif name == "web_search":
            return _web_search(tool_input["query"])
        elif name == "web_fetch":
            return _web_fetch(tool_input["url"])
        elif name == "run_code":
            return _run_code(tool_input["code"])
        elif name == "read_file":
            return _read_file(tool_input["path"])
        elif name == "write_file":
            return _write_file(tool_input["path"], tool_input["content"])
        elif name == "get_stripe_stats":
            return _get_stripe_stats(tool_input.get("days", 7))
        elif name == "list_marketplace_items":
            return _list_marketplace_items()
        elif name == "create_product":
            return _create_product(**tool_input)
        else:
            return f"Unknown tool: {name}"
    except Exception as e:
        return f"Tool error ({name}): {e}"


def _memory_write(category: str, content: str, key: str = "") -> str:
    if category == "daily_note":
        return memory.append_daily_note(content)
    elif category == "tacit":
        return memory.set_tacit(key or "note", content)
    else:
        return memory.write_knowledge(category, key or "default", content)


def _memory_read(category: str, key: str = "") -> str:
    if category == "all":
        return memory.build_memory_context()
    elif category == "daily_note":
        return memory.read_daily_note()
    elif category == "tacit":
        return json.dumps(memory.get_all_tacit(), indent=2)
    elif category == "recent_notes":
        return memory.get_recent_daily_notes(7)
    else:
        return memory.read_knowledge(category, key or "default")


def _web_search(query: str) -> str:
    # DuckDuckGo Lite scrape (no API key required)
    try:
        url = f"https://html.duckduckgo.com/html/?q={httpx.URL(query).__str__().replace('https://html.duckduckgo.com/html/?q=', '')}"
        resp = httpx.get(
            "https://html.duckduckgo.com/html/",
            params={"q": query},
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=15,
            follow_redirects=True,
        )
        # Extract result snippets from HTML (simple approach)
        text = resp.text
        import re
        snippets = re.findall(r'class="result__snippet"[^>]*>(.*?)</a>', text, re.DOTALL)
        titles = re.findall(r'class="result__title"[^>]*>.*?<a[^>]*>(.*?)</a>', text, re.DOTALL)
        urls = re.findall(r'class="result__url"[^>]*>(.*?)</span>', text, re.DOTALL)

        results = []
        for i, (title, snippet) in enumerate(zip(titles[:5], snippets[:5])):
            clean_title = re.sub(r'<[^>]+>', '', title).strip()
            clean_snippet = re.sub(r'<[^>]+>', '', snippet).strip()
            url_str = urls[i].strip() if i < len(urls) else ""
            results.append(f"{i+1}. {clean_title}\n   {url_str}\n   {clean_snippet}")

        return "\n\n".join(results) if results else "No results found."
    except Exception as e:
        return f"Search failed: {e}"


def _web_fetch(url: str) -> str:
    try:
        resp = httpx.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=20, follow_redirects=True)
        import re
        text = re.sub(r'<script[^>]*>.*?</script>', '', resp.text, flags=re.DOTALL)
        text = re.sub(r'<style[^>]*>.*?</style>', '', text, flags=re.DOTALL)
        text = re.sub(r'<[^>]+>', ' ', text)
        text = re.sub(r'\s+', ' ', text).strip()
        return text[:8000]
    except Exception as e:
        return f"Fetch failed: {e}"


def _run_code(code: str) -> str:
    result = subprocess.run(
        ["python3", "-c", code],
        capture_output=True,
        text=True,
        timeout=30,
    )
    output = result.stdout + (("\nSTDERR: " + result.stderr) if result.stderr else "")
    return output[:4000] or "(no output)"


def _read_file(path: str) -> str:
    full = Path("./data") / path
    if not full.exists():
        return f"File not found: {path}"
    return full.read_text()[:8000]


def _write_file(path: str, content: str) -> str:
    full = Path("./data") / path
    full.parent.mkdir(parents=True, exist_ok=True)
    full.write_text(content)
    return f"Written to data/{path}"


def _get_stripe_stats(days: int = 7) -> str:
    if not settings.stripe_secret_key:
        return "Stripe not configured (set STRIPE_SECRET_KEY in .env)"
    try:
        import stripe
        stripe.api_key = settings.stripe_secret_key
        import time
        since = int(time.time()) - days * 86400
        charges = stripe.Charge.list(created={"gte": since}, limit=100)
        total = sum(c.amount for c in charges.auto_paging_iter() if c.paid) / 100
        count = sum(1 for c in stripe.Charge.list(created={"gte": since}, limit=100).auto_paging_iter() if c.paid)
        return f"Last {days} days: ${total:.2f} from {count} charges"
    except Exception as e:
        return f"Stripe error: {e}"


def _list_marketplace_items() -> str:
    catalog_file = Path("./data/marketplace/catalog.json")
    if not catalog_file.exists():
        return "[]"
    return catalog_file.read_text()


def _create_product(name: str, description: str, price: float, content: str, product_type: str) -> str:
    import uuid
    product_id = str(uuid.uuid4())[:8]
    product = {
        "id": product_id,
        "name": name,
        "description": description,
        "price": price,
        "type": product_type,
        "created": date.today().isoformat(),
    }
    # Save content
    content_path = Path(f"./data/products/{product_id}.md")
    content_path.write_text(f"# {name}\n\n{content}")
    # Update catalog
    catalog_file = Path("./data/marketplace/catalog.json")
    catalog = json.loads(catalog_file.read_text()) if catalog_file.exists() else []
    catalog.append(product)
    catalog_file.write_text(json.dumps(catalog, indent=2))
    return f"Product created: {name} (ID: {product_id}, ${price})"
