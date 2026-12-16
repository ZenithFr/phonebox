"""Parse and push Waybar Nebula CSS color palettes to PhoneBox."""
from __future__ import annotations

import json
import os
import re
import urllib.request

DEFAULT_NEBULA_CSS = os.path.expanduser("~/.config/waybar/nebula.css")
DEFAULT_THEME_CONFIG = os.path.expanduser("~/.config/PhoneBox/ui/theme.json")
DEFAULT_PUSH_URL = "http://127.0.0.1:8765/api/push/nebula"

MONOCHROME_PALETTE: dict[str, str] = {
    "background": "#000000",
    "surface": "#0b0b0b",
    "text": "#ffffff",
    "muted": "#a3a3a3",
    "accent": "#ffffff",
    "border": "#2e2e2e",
    "red": "#f5f5f5",
    "green": "#ffffff",
    "yellow": "#d4d4d4",
}

_COLOR_RE = re.compile(r"@define-color\s+([a-zA-Z0-9_-]+)\s+(#[0-9a-fA-F]{6})\s*;")


def get_theme_config(path: str = DEFAULT_THEME_CONFIG) -> dict:
    """Load PhoneBox UI theme override config if present."""
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def is_monochrome_mode(path: str = DEFAULT_THEME_CONFIG) -> bool:
    """Return True when PhoneBox UI theme mode is locked to monochrome."""
    return str(get_theme_config(path).get("mode") or "").lower() == "monochrome"


def monochrome_palette(path: str = DEFAULT_THEME_CONFIG) -> dict[str, str]:
    """Return monochrome B&W palette tokens (with optional overrides in theme.json)."""
    colors = dict(MONOCHROME_PALETTE)
    custom = get_theme_config(path).get("palette")
    if isinstance(custom, dict):
        for k, v in custom.items():
            if isinstance(k, str) and isinstance(v, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", v.strip()):
                colors[k] = v.strip().lower()
    return colors


def parse_nebula_palette(path: str = DEFAULT_NEBULA_CSS) -> dict[str, str]:
    """Parse `@define-color <name> #xxxxxx;` entries into lowercase hex dict."""
    colors: dict[str, str] = {}
    try:
        with open(path, "r", encoding="utf-8") as fh:
            for line in fh:
                m = _COLOR_RE.match(line.strip())
                if m:
                    colors[m.group(1)] = m.group(2).lower()
    except OSError:
        return {}
    return colors


def push_nebula_palette(
    colors: dict[str, str], push_url: str = DEFAULT_PUSH_URL
) -> bool:
    """POST parsed Nebula palette to PhoneBox push endpoint."""
    payload = {"ok": bool(colors), "colors": colors}
    data = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    req = urllib.request.Request(
        push_url,
        data=data,
        method="POST",
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=1.5) as resp:
            return 200 <= resp.status < 300
    except Exception:
        return False
