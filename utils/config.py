import json
from pathlib import Path

CONFIG_FILE = Path(__file__).parent.parent / "config.json"

DEFAULTS = {
    "zotero_api_key": "",
    "zotero_library_id": "",
    "zotero_library_type": "user",
    "openai_api_key": "",
    "openai_model": "gpt-4o",
    "obsidian_vault": "",
    "obsidian_subfolder": "Papers",
}


def load() -> dict:
    if not CONFIG_FILE.exists():
        return dict(DEFAULTS)
    try:
        data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        return {**DEFAULTS, **data}
    except Exception:
        return dict(DEFAULTS)


def save(cfg: dict) -> None:
    CONFIG_FILE.write_text(
        json.dumps(cfg, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def clear_key(field: str) -> None:
    cfg = load()
    cfg[field] = ""
    save(cfg)
