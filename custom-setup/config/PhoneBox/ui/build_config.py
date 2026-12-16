#!/usr/bin/env python3
"""Compile modular PhoneBox Monochrome HUD widgets, upload custom font, and apply config."""

from __future__ import annotations

import argparse
import copy
import json
import os
import sys
import urllib.error
import urllib.request
from typing import Any

UI_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_CONFIG_PATH = os.path.expanduser("~/.config/PhoneBox/config.json")
DEFAULT_FONT_PATH = os.path.expanduser(
    "~/.local/share/fonts/craft-fonts/fonts/inter/Inter-Regular.ttf"
)
DEFAULT_BASE_URL = "http://127.0.0.1:8765"

DECK_IDS: list[str] = []
SHORTCUTS: list[dict[str, Any]] = []

MEDIA_FOCUS_RULE: dict[str, Any] = {
    "id": "media-focus-auto",
    "name": "Music -> Media",
    "enabled": False,
    "when": "media-playing",
    "match": "",
    "then": "goto",
    "page": "media",
    "level": "info",
    "whileActive": True,
    "priority": 3,
    "forSec": 1,
    "cooldownMin": 0,
    "sound": False,
}

FULLSCREEN_AOD_FOR_SEC = 1


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def validate_grid(widgets: list[dict[str, Any]], cols: int = 12, rows: int = 6) -> None:
    """Validate 12x6 widget grid coordinates for bounds and zero overlaps."""
    if not isinstance(widgets, list):
        raise ValueError("widgets must be a list")

    occupied: dict[tuple[int, int], str] = {}
    for idx, widget in enumerate(widgets):
        if not isinstance(widget, dict):
            raise ValueError(f"widget[{idx}] must be a dict")
        wid = str(widget.get("id") or f"index:{idx}")
        x = widget.get("x")
        y = widget.get("y")
        w = widget.get("w")
        h = widget.get("h")

        if not all(_is_int(v) for v in (x, y, w, h)):
            raise ValueError(f"widget {wid!r} must have integer x, y, w, h")
        if w < 1 or h < 1:
            raise ValueError(f"widget {wid!r} has non-positive size ({w}x{h})")
        if x < 0 or y < 0 or x + w > cols or y + h > rows:
            raise ValueError(
                f"widget {wid!r} ({x},{y},{w},{h}) is out of {cols}x{rows} bounds"
            )

        for cx in range(x, x + w):
            for cy in range(y, y + h):
                cell = (cx, cy)
                if cell in occupied:
                    raise ValueError(
                        f"widget {wid!r} overlaps {occupied[cell]!r} at cell {cell}"
                    )
                occupied[cell] = wid


def _read_text(path: str) -> str:
    with open(path, "r", encoding="utf-8") as fh:
        return fh.read()


def _load_vendor_script(vendor_dir: str | None, filename: str) -> str:
    if not vendor_dir:
        return ""
    path = os.path.join(vendor_dir, filename)
    if not os.path.isfile(path):
        return ""
    raw = _read_text(path).strip()
    if not raw:
        return ""
    # Guard against closing script tags inside third-party bundles.
    raw = raw.replace("</script>", "<\\/script>")
    return f"<script>\n{raw}\n</script>"


def compile_widget_html(
    widget_path: str,
    shared_css: str,
    shared_js: str,
    vendor_dir: str | None = None,
) -> str:
    """Inline shared CSS, JS, and any requested vendor bundles into widget HTML."""
    html = _read_text(widget_path)

    resolved_vendor = vendor_dir
    if resolved_vendor is None:
        candidate = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(widget_path))), "vendor"
        )
        if os.path.isdir(candidate):
            resolved_vendor = candidate

    css_block = f"<style>\n{shared_css.rstrip()}\n</style>"
    js_block = f"<script>\n{shared_js.rstrip()}\n</script>"
    html = html.replace("<!-- SHARED_CSS -->", css_block)
    html = html.replace("<!-- SHARED_JS -->", js_block)
    html = html.replace("<!-- VENDOR_GSAP -->", _load_vendor_script(resolved_vendor, "gsap.min.js"))
    html = html.replace("<!-- VENDOR_ANIME -->", _load_vendor_script(resolved_vendor, "anime.min.js"))
    html = html.replace("<!-- VENDOR_THREE -->", _load_vendor_script(resolved_vendor, "three.min.js"))
    html = html.replace("<!-- VENDOR_BKLIT -->", _load_vendor_script(resolved_vendor, "bklit.min.js"))
    return html


def _html_widget(
    widget_id: str,
    x: int,
    y: int,
    w: int,
    h: int,
    html: str,
) -> dict[str, Any]:
    return {
        "id": widget_id,
        "type": "html",
        "x": x,
        "y": y,
        "w": w,
        "h": h,
        "options": {
            "html": html,
            "url": "",
            "transparent": False,
            "swipe": True,
        },
    }


def merge_rules(existing: Any) -> list[dict[str, Any]]:
    """Preserve existing rules (tuning fullscreen-aod forSec for Clock->AOD morph) and add media rule."""
    rules: list[dict[str, Any]] = []
    if isinstance(existing, list):
        for r in existing:
            if isinstance(r, dict) and r.get("id") != MEDIA_FOCUS_RULE["id"]:
                rc = copy.deepcopy(r)
                if rc.get("id") == "fullscreen-aod" and int(rc.get("forSec") or 0) < FULLSCREEN_AOD_FOR_SEC:
                    rc["forSec"] = FULLSCREEN_AOD_FOR_SEC
                rules.append(rc)
    rules.append(copy.deepcopy(MEDIA_FOCUS_RULE))
    return rules


def build_config(base_cfg: dict[str, Any], ui_dir: str = UI_DIR) -> dict[str, Any]:
    """Build Monochrome Noir PhoneBox config preserving non-UI top-level keys."""
    cfg = copy.deepcopy(base_cfg)

    shared_css = _read_text(os.path.join(ui_dir, "shared.css"))
    shared_js = _read_text(os.path.join(ui_dir, "shared.js"))
    widgets_dir = os.path.join(ui_dir, "widgets")
    vendor_candidate = os.path.join(ui_dir, "vendor")
    vendor_dir = vendor_candidate if os.path.isdir(vendor_candidate) else ""

    def compile_w(filename: str) -> str:
        return compile_widget_html(
            os.path.join(widgets_dir, filename),
            shared_css,
            shared_js,
            vendor_dir=vendor_dir,
        )

    display = cfg.get("display")
    if not isinstance(display, dict):
        display = {}
    wallpaper = display.get("wallpaper")
    if not isinstance(wallpaper, dict):
        wallpaper = {}
    appearance = display.get("appearance")
    if not isinstance(appearance, dict):
        appearance = {}

    display["theme"] = "amoled"
    display["accent"] = "#ffffff"
    display["pageBar"] = "auto"
    display["artTint"] = False
    display["touchGraceSec"] = 0
    display["standby"] = "data"
    display["standbyGraceSec"] = 20
    display["nightWhenUnreachable"] = True
    display["unreachableNightDelayMin"] = 1
    display["rotationEnabled"] = False
    display["idleReturnSec"] = 0
    display["noShadows"] = True
    display["rotationSec"] = 18
    display["rotationPages"] = ["home", "system"]
    display["wallpaper"] = {**wallpaper, "dim": 92, "blur": 0}
    display["appearance"] = {
        **appearance,
        "style": "cards",
        "font": "custom",
        "radius": 14,
        "gap": 12,
        "padding": 12,
        "pagePadding": 14,
    }
    cfg["display"] = display

    pages: list[dict[str, Any]] = [
        {
            "id": "home",
            "title": "Home",
            "icon": "◻",
            "enabled": True,
            "widgets": [
                _html_widget("home-clock", 0, 0, 5, 4, compile_w("home-clock.html")),
                _html_widget(
                    "home-context", 5, 0, 7, 4, compile_w("home-context.html")
                ),
                _html_widget(
                    "home-telemetry", 0, 4, 6, 2, compile_w("home-telemetry.html")
                ),
                _html_widget("home-ai", 6, 4, 6, 2, compile_w("home-ai.html")),
            ],
        },
        {
            "id": "system",
            "title": "System",
            "icon": "▤",
            "enabled": True,
            "widgets": [
                _html_widget(
                    "sys-overview", 0, 0, 5, 3, compile_w("sys-overview.html")
                ),
                _html_widget(
                    "sys-procs", 5, 0, 7, 3, compile_w("sys-procs.html")
                ),
                _html_widget(
                    "sys-chart-cpu", 0, 3, 6, 3, compile_w("sys-chart-cpu.html")
                ),
                _html_widget(
                    "sys-chart-net", 6, 3, 6, 3, compile_w("sys-chart-net.html")
                ),
            ],
        },
        {
            "id": "media",
            "title": "Media",
            "icon": "◈",
            "enabled": True,
            "widgets": [
                _html_widget("media-focus", 0, 0, 8, 6, compile_w("media-focus.html")),
                {
                    "id": "clock",
                    "type": "clock",
                    "x": 8,
                    "y": 0,
                    "w": 4,
                    "h": 2,
                    "options": {"status": False, "weather": True},
                },
                {
                    "id": "forecast",
                    "type": "forecast",
                    "x": 8,
                    "y": 2,
                    "w": 4,
                    "h": 4,
                    "options": {"mode": "daily"},
                },
            ],
        },
        {
            "id": "clock",
            "title": "Clock",
            "icon": "◷",
            "enabled": True,
            "widgets": [
                _html_widget("client-clock", 0, 0, 12, 6, compile_w("client-clock.html")),
            ],
        },
    ]

    for page in pages:
        validate_grid(page["widgets"], cols=12, rows=6)

    cfg["pages"] = pages
    cfg["shortcuts"] = copy.deepcopy(SHORTCUTS)
    cfg["rules"] = merge_rules(cfg.get("rules"))
    return cfg


def _get_settings(base_url: str, timeout: float = 5.0) -> tuple[dict[str, Any], str]:
    url = base_url.rstrip("/") + "/api/settings"
    req = urllib.request.Request(url, method="GET")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        version = resp.headers.get("X-Config-Version", "")
        raw = resp.read().decode("utf-8")
        return json.loads(raw), version


def _put_settings(
    base_url: str, cfg: dict[str, Any], version: str, timeout: float = 10.0
) -> dict[str, Any]:
    url = base_url.rstrip("/") + "/api/settings"
    headers = {"Content-Type": "application/json"}
    if version:
        headers["X-Config-Version"] = version
    body = json.dumps(cfg, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers=headers, method="PUT")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8").strip()
        if raw:
            try:
                parsed = json.loads(raw)
                if isinstance(parsed, dict):
                    return parsed
            except json.JSONDecodeError:
                pass
        return {"ok": True, "status": resp.status}


def upload_custom_font(
    font_path: str = DEFAULT_FONT_PATH,
    base_url: str = DEFAULT_BASE_URL,
    timeout: float = 10.0,
) -> dict[str, Any]:
    """Upload TTF/OTF/WOFF2 font binary to PhoneBoxAgent custom font endpoint."""
    if not font_path or not os.path.isfile(font_path):
        return {"ok": False, "skipped": True, "reason": "font file not found"}
    with open(font_path, "rb") as fh:
        data = fh.read()
    url = base_url.rstrip("/") + "/api/settings/font"
    for attempt in range(2):
        _, version = _get_settings(base_url, timeout=timeout)
        headers = {"Content-Type": "application/octet-stream"}
        if version:
            headers["X-Config-Version"] = version
        req = urllib.request.Request(url, data=data, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read().decode("utf-8").strip()
                return json.loads(raw) if raw else {"ok": True, "status": resp.status}
        except urllib.error.HTTPError as exc:
            if exc.code == 409 and attempt == 0:
                continue
            raise
    return {"ok": False}


def apply_config(
    ui_dir: str = UI_DIR,
    base_url: str = DEFAULT_BASE_URL,
    font_path: str | None = None,
) -> dict[str, Any]:
    """Upload custom font (if present), compile UI config, and PUT with 409 retry once."""
    if font_path and os.path.isfile(font_path):
        upload_custom_font(font_path=font_path, base_url=base_url)

    live_cfg, version = _get_settings(base_url)
    compiled = build_config(live_cfg, ui_dir)
    try:
        return _put_settings(base_url, compiled, version)
    except urllib.error.HTTPError as exc:
        if exc.code != 409:
            raise
        live_cfg, version = _get_settings(base_url)
        compiled = build_config(live_cfg, ui_dir)
        return _put_settings(base_url, compiled, version)


def _summarize(cfg: dict[str, Any]) -> dict[str, Any]:
    disp = cfg["display"]
    return {
        "theme": disp["theme"],
        "accent": disp["accent"],
        "font": disp["appearance"]["font"],
        "pageBar": disp["pageBar"],
        "artTint": disp["artTint"],
        "rotationEnabled": disp["rotationEnabled"],
        "rotationSec": disp["rotationSec"],
        "rotationPages": disp["rotationPages"],
        "rules": [r.get("id") for r in cfg.get("rules", []) if isinstance(r, dict)],
        "pages": [
            {"id": p["id"], "widgets": len(p["widgets"])} for p in cfg["pages"]
        ],
        "shortcuts": len(cfg["shortcuts"]),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build and apply PhoneBox UI config.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate and print summary stats without modifying live settings (default).",
    )
    mode.add_argument(
        "--apply",
        action="store_true",
        help="Apply compiled UI config and custom font to live PhoneBoxAgent /api/settings.",
    )
    parser.add_argument("--ui-dir", default=UI_DIR, help="Path to PhoneBox ui directory.")
    parser.add_argument(
        "--config", default=DEFAULT_CONFIG_PATH, help="Base config.json for dry-run."
    )
    parser.add_argument(
        "--font",
        default=DEFAULT_FONT_PATH,
        help="Path to custom TTF/OTF font to upload during --apply (empty skips).",
    )
    parser.add_argument(
        "--base-url", default=DEFAULT_BASE_URL, help="PhoneBoxAgent base URL."
    )
    args = parser.parse_args(argv)

    if args.apply:
        res = apply_config(
            ui_dir=args.ui_dir,
            base_url=args.base_url,
            font_path=args.font or None,
        )
        print(json.dumps({"applied": True, "response": res}, indent=2))
        return 0

    with open(args.config, "r", encoding="utf-8") as fh:
        base_cfg = json.load(fh)
    compiled = build_config(base_cfg, args.ui_dir)
    print(json.dumps({"dry_run": True, **_summarize(compiled)}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
