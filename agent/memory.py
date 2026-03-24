"""
3-layer memory system (Felix Craft architecture):
  Layer 1 - Knowledge graph: PARA-method file structure (Projects, Areas, Resources, Archive)
  Layer 2 - Daily notes: running log of each day's activity and decisions
  Layer 3 - Tacit knowledge: learned workflows, preferences, and patterns
"""
import json
from datetime import date
from pathlib import Path
from typing import Any

from config.settings import settings


KNOWLEDGE_DIR = Path(settings.memory_dir) / "knowledge"
DAILY_DIR = Path(settings.daily_notes_dir)
TACIT_FILE = Path(settings.memory_dir) / "tacit_knowledge.json"

for d in [KNOWLEDGE_DIR / "projects", KNOWLEDGE_DIR / "areas",
          KNOWLEDGE_DIR / "resources", KNOWLEDGE_DIR / "archive", DAILY_DIR]:
    d.mkdir(parents=True, exist_ok=True)


# ── Layer 1: Knowledge graph ──────────────────────────────────────────────────

def write_knowledge(category: str, key: str, content: str) -> str:
    """category: projects | areas | resources | archive"""
    path = KNOWLEDGE_DIR / category / f"{key}.md"
    path.write_text(content)
    return f"Written to knowledge/{category}/{key}.md"


def read_knowledge(category: str, key: str) -> str:
    path = KNOWLEDGE_DIR / category / f"{key}.md"
    return path.read_text() if path.exists() else ""


def list_knowledge(category: str) -> list[str]:
    d = KNOWLEDGE_DIR / category
    return [f.stem for f in d.glob("*.md")] if d.exists() else []


def read_all_knowledge() -> dict[str, dict[str, str]]:
    result = {}
    for cat in ["projects", "areas", "resources", "archive"]:
        result[cat] = {}
        for key in list_knowledge(cat):
            result[cat][key] = read_knowledge(cat, key)
    return result


# ── Layer 2: Daily notes ──────────────────────────────────────────────────────

def _daily_path(day: date | None = None) -> Path:
    day = day or date.today()
    return DAILY_DIR / f"{day.isoformat()}.md"


def append_daily_note(note: str, day: date | None = None) -> str:
    path = _daily_path(day)
    existing = path.read_text() if path.exists() else ""
    from datetime import datetime
    ts = datetime.now().strftime("%H:%M")
    path.write_text(existing + f"\n[{ts}] {note}")
    return f"Appended to daily note {path.name}"


def read_daily_note(day: date | None = None) -> str:
    path = _daily_path(day)
    return path.read_text() if path.exists() else ""


def get_recent_daily_notes(days: int = 7) -> str:
    from datetime import timedelta
    today = date.today()
    notes = []
    for i in range(days):
        d = today - timedelta(days=i)
        content = read_daily_note(d)
        if content:
            notes.append(f"=== {d.isoformat()} ===\n{content}")
    return "\n\n".join(notes)


# ── Layer 3: Tacit knowledge ──────────────────────────────────────────────────

def _load_tacit() -> dict[str, Any]:
    if TACIT_FILE.exists():
        return json.loads(TACIT_FILE.read_text())
    return {}


def _save_tacit(data: dict[str, Any]) -> None:
    TACIT_FILE.write_text(json.dumps(data, indent=2))


def set_tacit(key: str, value: Any) -> str:
    data = _load_tacit()
    data[key] = value
    _save_tacit(data)
    return f"Tacit knowledge updated: {key}"


def get_tacit(key: str, default: Any = None) -> Any:
    return _load_tacit().get(key, default)


def get_all_tacit() -> dict[str, Any]:
    return _load_tacit()


# ── Full memory dump (for agent context) ─────────────────────────────────────

def build_memory_context() -> str:
    sections = []

    tacit = get_all_tacit()
    if tacit:
        sections.append("## Tacit Knowledge\n" + json.dumps(tacit, indent=2))

    recent = get_recent_daily_notes(3)
    if recent:
        sections.append("## Recent Daily Notes (last 3 days)\n" + recent)

    knowledge = read_all_knowledge()
    for cat, entries in knowledge.items():
        for key, content in entries.items():
            if content:
                sections.append(f"## Knowledge: {cat}/{key}\n{content}")

    return "\n\n".join(sections)
