# PhoneBox Complete UI Overhaul Implementation Plan (Shipped Revision)

> **Status:** Implemented & deployed (2026-12-15 Passive Monochrome Noir HUD + Three.js / GSAP / Anime.js revision).

**Goal:** Deliver a passive, button-free 3-page **Monochrome Noir HUD** (`Home`, `System`, `Media`) on Vivo 1951 behind Baby Touch Lock (`com.babytouchlock`), using `amoled` B&W theming, `Inter-Regular.ttf` custom font upload, hands-free rotation (`home` ↔ `system`) + music auto-switch rule (`media`), live Hyprland workspace/window bridge telemetry, and Three.js / GSAP / Anime.js animations.

**Architecture:** Modular widget HTML/CSS/JS sources + vendored minified JS libraries (`ui/vendor/{gsap,anime,three}.min.js`) live in `~/.config/PhoneBox/ui/` and compile via `build_config.py` onto live `~/.config/PhoneBox/config.json` (preserving sensitive keys and `fullscreen-aod`, while adding `media-focus-auto`). `~/.config/PhoneBox/ui/theme.json` locks `nebula_palette.py`, `phonebox-sync-theme`, and `phonebox-pc-bridge` to Monochrome Noir (`#000000` / `#ffffff`) with grayscale wallpaper conversion.

**Tech Stack:** Python 3 (`unittest`, `urllib`, Pillow), HTML5 / ES2020 / CSS3, GSAP 3.12.5, Anime.js 3.2.2, Three.js r147 UMD (`WebGLRenderer`), `PhoneBoxAgent` `0.11.5` HTTP API (`127.0.0.1:8765`), `node --check`, `adb`.

**Spec:** [2026-12-14-phonebox-ui-overhaul-design.md](file:///home/zenith/.config/PhoneBox/docs/2026-12-14-phonebox-ui-overhaul-design.md)

## Global Constraints

- Target panel hardware: Vivo 1951 (`1080×2340` landscape, Helio P35, WebView 157, ghost-glitched touch screen). No `backdrop-filter`; WebGL (`three.min.js`) capped at ~28fps / `dpr <= 1.25` and auto-paused when hidden; zero interactive `<button>`/`<input>`/`shortcuts`.
- Every custom `html` widget sets `"swipe": true` and `"transparent": false` inside the `12 × 6` grid (`shortcuts: []`).
- All dynamic strings rendered with `innerHTML` pass through `esc()`.
- Non-UI sections (`lan`, `weather`, `night`, `claude`, `antigravity`, `controls`, `codexBar`, etc.) and `fullscreen-aod` rule preserved intact; `media-focus-auto` merged idempotently.

## Review Focus

1. **Cold-start / missing push payloads (`push.nebula`, `push.weather`, `push.notif`, `state.pc`):** Widgets must render cleanly with fallback Nebula colors and `–` placeholders without throwing `TypeError` on missing/null keys. (Pinned in Task 3 & Task 4 JS smoke checks.)
2. **Untrusted markup/quotes in D-Bus notifications, window titles, or torrent names:** Dynamic fields inserted via `innerHTML` must escape `& < > "` cleanly. (Pinned in Task 3 XSS escaping test.)
3. **12×6 grid overlap, out-of-bounds placement, or missing `swipe: true` on `html` widgets:** Compiler validation must reject overlapping/OOB layouts and enforce `"swipe": true`. (Pinned in Task 2 `test_build_config.py`.)
4. **Config overwrite or `X-Config-Version` conflict stripping tokens/rules:** `build_config.py` must merge onto base config, preserve all non-UI keys, and handle `X-Config-Version` cleanly. (Pinned in Task 2 `test_build_config.py`.)
5. **Partial/missing `nebula.css` or stale D-Bus notifications:** `parse_nebula_palette()` must tolerate missing tokens/files, and `read_active_notif()` must revert to `{"active": false}` once `now >= expiresAt`. (Pinned in Task 1 `test_bridge.py`.)

---

## File Structure

- Create: `~/.config/PhoneBox/ui/nebula_palette.py` — Shared `nebula.css` parser + `/api/push/nebula` helper.
- Modify: `~/.local/bin/phonebox-sync-theme` — Push full Nebula palette alongside accent/wallpaper sync.
- Modify: `~/.local/bin/phonebox-pc-bridge` — Add `nebula_loop()` and `notif_loop()` pushing `/api/push/nebula` and `/api/push/notif`.
- Create: `~/.config/PhoneBox/ui/shared.css` — Nebula HUD CSS custom properties, typography, pills, progress bars, sparkline & tabular metric helpers.
- Create: `~/.config/PhoneBox/ui/shared.js` — Shared `esc()`, formatters (`fmtTok`, `fmtB`, `fmtEta`, `fmtAgo`, `fmtUptime`), and `applyNebula(p)` helper subscribing to `push.nebula`.
- Create: `~/.config/PhoneBox/ui/widgets/home-clock.html` — Page 1 top-left `(0,0,5,4)` hero clock, weather, phone battery, and compact latest shell command.
- Create: `~/.config/PhoneBox/ui/widgets/home-context.html` — Page 1 top-right `(5,0,7,4)` priority context card (D-Bus notification banner, AGY/OC sessions, Now Playing controls, calm fallback).
- Create: `~/.config/PhoneBox/ui/widgets/home-telemetry.html` — Page 1 bottom-left `(0,4,6,2)` unified PC telemetry strip (CPU/temp, RAM/swap, Net, Ping + sparkline).
- Create: `~/.config/PhoneBox/ui/widgets/home-ai.html` — Page 1 bottom-right `(6,4,6,2)` qBit override + rotating AGY quotas/tokens & OpenCode Zen key strip.
- Create: `~/.config/PhoneBox/ui/widgets/sys-overview.html` — Page 2 top-left `(0,0,5,3)` host telemetry breakdown (CPU/temp, RAM/Swap, `/` Disk, Ping, Intel GPU clock, uptime).
- Create: `~/.config/PhoneBox/ui/build_config.py` — Validates widgets/grid/shortcuts, compiles HTML fragments with `shared.css`/`shared.js`, merges onto base config, and optionally applies via `PUT /api/settings`.
- Create: `~/.config/PhoneBox/ui/tests/test_bridge.py` — Unit tests for `nebula_palette.py` and `phonebox-pc-bridge` notification/palette helpers.
- Create: `~/.config/PhoneBox/ui/tests/test_build_config.py` — Unit tests for grid validation, `swipe: true`, shortcut filtering, config preservation, HTML structure, `node --check`, and simulated payload/XSS smoke runs.

---

### Task 1: Shared Nebula Palette Parser & Bridge Pushers (`nebula` + `notif`)

**Files:**
- Create: `~/.config/PhoneBox/ui/nebula_palette.py`
- Modify: `~/.local/bin/phonebox-sync-theme`
- Modify: `~/.local/bin/phonebox-pc-bridge`
- Test: `~/.config/PhoneBox/ui/tests/test_bridge.py`

**Interfaces:**
- Produces in `nebula_palette.py`:
  - `parse_nebula_palette(path: str = DEFAULT_NEBULA_CSS) -> dict[str, str]`
  - `push_nebula_palette(colors: dict[str, str], push_url: str = "http://127.0.0.1:8765/api/push/nebula") -> bool`
- Produces in `phonebox-pc-bridge`:
  - `read_active_notif(now: float | None = None, path: str = NOTIF_FILE) -> dict`
  - `fetch_nebula_palette(path: str = NEBULA_CSS_PATH) -> dict`

- [ ] **Step 1: Write failing tests in `~/.config/PhoneBox/ui/tests/test_bridge.py`**

```python
import json, os, sys, tempfile, time, unittest
import importlib.machinery, importlib.util

UI_DIR = os.path.expanduser("~/.config/PhoneBox/ui")
sys.path.insert(0, UI_DIR)


def load_script(path, name):
    loader = importlib.machinery.SourceFileLoader(name, path)
    spec = importlib.util.spec_from_loader(name, loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    return mod


class BridgeTests(unittest.TestCase):
    def test_parse_nebula_palette_extracts_tokens_and_tolerates_missing(self):
        from nebula_palette import parse_nebula_palette
        with tempfile.NamedTemporaryFile("w", delete=False) as tf:
            tf.write("/* Generated */\n@define-color background #14110f;\n@define-color accent #ae876f;\n")
            p = tf.name
        try:
            res = parse_nebula_palette(p)
            self.assertEqual(res["background"], "#14110f")
            self.assertEqual(res["accent"], "#ae876f")
            self.assertEqual(parse_nebula_palette(p + ".missing"), {})
        finally:
            os.unlink(p)

    def test_read_active_notif_respects_ttl_expiry(self):
        bridge = load_script(os.path.expanduser("~/.local/bin/phonebox-pc-bridge"), "pb_bridge")
        with tempfile.NamedTemporaryFile("w", delete=False) as tf:
            json.dump({"app": "Notify", "summary": "Hi", "body": "Body", "expiresAt": 200.0}, tf)
            p = tf.name
        try:
            live = bridge.read_active_notif(now=150.0, path=p)
            self.assertTrue(live["active"])
            self.assertEqual(live["summary"], "Hi")
            expired = bridge.read_active_notif(now=200.0, path=p)
            self.assertEqual(expired, {"active": False})
        finally:
            os.unlink(p)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m unittest discover -s ~/.config/PhoneBox/ui/tests -p "test_bridge.py" -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'nebula_palette'`.

- [ ] **Step 3: Create `~/.config/PhoneBox/ui/nebula_palette.py` and wire into `phonebox-sync-theme` & `phonebox-pc-bridge`**

Implement `parse_nebula_palette(path)` matching `@define-color <name> #xxxxxx;` (lowercased hex) and `push_nebula_palette(colors, push_url)` posting `{"ok": bool(colors), "colors": colors}` to `/api/push/nebula`.
Update `~/.local/bin/phonebox-sync-theme` to insert `~/.config/PhoneBox/ui` into `sys.path`, call `parse_nebula_palette` + `push_nebula_palette` after theme/wallpaper sync (preserving existing `parse_nebula` behavior and `sys.argv[1]` accent override).
Update `~/.local/bin/phonebox-pc-bridge` to add `NEBULA_CSS_PATH`, `read_active_notif(now, path)` (returning `{"active": False}` when missing, invalid JSON, or `now >= expiresAt`), `fetch_nebula_palette(path)` (returning `{"ok": bool(colors), "colors": colors}`), `notif_loop()` (`_push_loop("notif", read_active_notif, 1.0, 15.0)`), and `nebula_loop()` (`_push_loop("nebula", fetch_nebula_palette, 5.0, 60.0)`), and start both threads in `main()`.

- [ ] **Step 4: Run `test_bridge.py` to verify it passes**

Run: `python3 -m unittest discover -s ~/.config/PhoneBox/ui/tests -p "test_bridge.py" -v`
Expected: PASS (2/2 tests).

---

### Task 2: Shared Nebula HUD Layer (`shared.css` / `shared.js`) & Config Compiler (`build_config.py`)

**Files:**
- Create: `~/.config/PhoneBox/ui/shared.css`
- Create: `~/.config/PhoneBox/ui/shared.js`
- Create: `~/.config/PhoneBox/ui/build_config.py`
- Test: `~/.config/PhoneBox/ui/tests/test_build_config.py`

**Interfaces:**
- Produces in `shared.css`: CSS custom properties `--nb-bg`, `--nb-surface`, `--nb-text`, `--nb-muted`, `--nb-accent`, `--nb-border`, `--nb-red`, `--nb-green`, `--nb-yellow`, `--nb-teal: #2dd4bf`; base layout `.wrap`, `.hdr`, `.pill`, `.bar`/`.fill`, `.mono`, `.tnum`, `.trunc`.
- Produces in `shared.js`: `esc(s)`, `fmtTok(n)`, `fmtB(b)`, `fmtGb(gb)`, `fmtEta(s)`, `fmtAgo(ts)`, `fmtUptime(sec)`, `applyNebula(pushData)`.
- Produces in `build_config.py`:
  - `validate_grid(widgets: list[dict], cols: int = 12, rows: int = 6) -> None` (raises `ValueError` on overlap or OOB)
  - `compile_widget_html(widget_path: str, shared_css: str, shared_js: str) -> str`
  - `build_config(base_cfg: dict, ui_dir: str) -> dict`
  - `apply_config(cfg: dict, base_url: str = "http://127.0.0.1:8765") -> dict` (`GET /api/settings` for `X-Config-Version`, `PUT /api/settings` with retry once on 409)
  - CLI entrypoint `python3 build_config.py [--dry-run | --apply]`

- [ ] **Step 1: Write failing tests in `~/.config/PhoneBox/ui/tests/test_build_config.py`**

```python
import copy, os, sys, tempfile, unittest

UI_DIR = os.path.expanduser("~/.config/PhoneBox/ui")
sys.path.insert(0, UI_DIR)


class BuildConfigTests(unittest.TestCase):
    def test_validate_grid_rejects_overlap_and_oob(self):
        from build_config import validate_grid
        with self.assertRaises(ValueError):
            validate_grid([{"id": "a", "x": 0, "y": 0, "w": 6, "h": 4}, {"id": "b", "x": 5, "y": 0, "w": 4, "h": 2}])
        with self.assertRaises(ValueError):
            validate_grid([{"id": "a", "x": 8, "y": 0, "w": 5, "h": 2}])

    def test_build_config_preserves_sensitive_keys_and_enforces_ui_rules(self):
        from build_config import build_config
        with tempfile.TemporaryDirectory() as tmp:
            os.makedirs(os.path.join(tmp, "widgets"))
            open(os.path.join(tmp, "shared.css"), "w").write("body{color:var(--nb-text)}")
            open(os.path.join(tmp, "shared.js"), "w").write("const esc=(s)=>s;")
            for name in ("home-clock.html", "home-context.html", "home-telemetry.html", "home-ai.html", "sys-overview.html"):
                open(os.path.join(tmp, "widgets", name), "w").write("<!-- SHARED_CSS --><div>ok</div><!-- SHARED_JS -->")
            base = {
                "lan": {"enabled": True, "port": 8766, "token": "keep-tok", "webhookToken": "keep-wh"},
                "weather": {"city": "Thrissur", "lat": 10.52, "lon": 76.21, "unit": "celsius"},
                "night": {"enabled": True, "start": "00:30", "end": "07:30", "brightness": 0.02},
                "claude": {"phoneApprovals": True},
                "antigravity": {"sessions": True, "shareSessionTitles": True},
                "rules": [{"id": "fullscreen-aod", "enabled": True}],
                "display": {"accent": "#ae876f", "hour12": True, "showSeconds": True},
                "pages": [{"id": "old", "widgets": []}],
                "shortcuts": [],
            }
            out = build_config(copy.deepcopy(base), tmp)
        self.assertEqual(out["lan"]["token"], "keep-tok")
        self.assertEqual(out["rules"], base["rules"])
        self.assertEqual(out["display"]["theme"], "depth")
        self.assertEqual(out["display"]["pageBar"], "auto")
        self.assertEqual(out["display"]["appearance"]["style"], "default")
        self.assertEqual([p["id"] for p in out["pages"]], ["home", "system", "media"])
        for p in out["pages"]:
            for w in p["widgets"]:
                if w["type"] == "html":
                    self.assertTrue(w["options"].get("swipe"), f"{w['id']} missing swipe:true")
                    self.assertFalse(w["options"].get("transparent"))
        cmds = " ".join(s.get("cmd", "") for s in out["shortcuts"])
        for forbidden in ("x-terminal-emulator", "gnome-control-center", "gnome-system-monitor"):
            self.assertNotIn(forbidden, cmds)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m unittest discover -s ~/.config/PhoneBox/ui/tests -p "test_build_config.py" -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'build_config'`.

- [ ] **Step 3: Implement `shared.css`, `shared.js`, and `build_config.py`**

Write `shared.css` (without any `backdrop-filter`) defining the Nebula HUD CSS variables, typography (`Roboto, system-ui, sans-serif` default + `.mono` / `.tnum`), card layout `.wrap`, status `.pill`, `.bar`/`.fill`, and clean subtle borders.
Write `shared.js` implementing `esc`, `fmtTok`, `fmtB`, `fmtGb`, `fmtEta`, `fmtAgo`, `fmtUptime`, and `applyNebula(p)` (updating `--nb-*` CSS variables on `:root` when `p.nebula.data.colors` arrives) plus `phonebox.on("push", applyNebula)`.
Write `build_config.py` compiling `widgets/*.html` placeholders (`<!-- SHARED_CSS -->` / `<!-- SHARED_JS -->`), validating all 3 page grids (`home`, `system`, `media`), building the 12 curated Deck shortcuts (`terminal`, `files`, `browser`, `youtui`, `btop`, `nvim`, `wallpaper`, `media_toggle`, `mute`, `vol_down`, `vol_up`, `lock`) plus 2 hidden media shortcuts (`media_prev`, `media_next`) excluded from Page 2 `shortcuts.options.ids`, setting `display` (`theme: "depth"`, `artTint: true`, `pageBar: "auto"`, `wallpaper: {"dim": 68, "blur": 12}`, `appearance: {"style": "default", "font": "sans", "radius": 18, "gap": 10, "padding": 12, "pagePadding": 14}`), and providing `apply_config()`.

- [ ] **Step 4: Run `test_build_config.py` to verify Task 2 passes**

Run: `python3 -m unittest discover -s ~/.config/PhoneBox/ui/tests -p "test_build_config.py" -v`
Expected: PASS.

---

### Task 3: Home Page HTML Widgets (`home-clock`, `home-context`, `home-telemetry`, `home-ai`)

**Files:**
- Create: `~/.config/PhoneBox/ui/widgets/home-clock.html`
- Create: `~/.config/PhoneBox/ui/widgets/home-context.html`
- Create: `~/.config/PhoneBox/ui/widgets/home-telemetry.html`
- Create: `~/.config/PhoneBox/ui/widgets/home-ai.html`
- Test: `~/.config/PhoneBox/ui/tests/test_widgets.py`

**Interfaces:**
- Consumes from `shared.css` / `shared.js`: `--nb-*` variables, `esc()`, `fmtTok()`, `fmtB()`, `fmtEta()`, `fmtAgo()`, `fmtUptime()`.
- Consumes `phonebox` events:
  - `home-clock.html`: `push` (`phonebat`, `weather`, `agentwork`), calls `phonebox.goto('system')` on footer tap.
  - `home-context.html`: `push` (`notif`, `agentwork`, `tokenusage`), `state` (`media`, `pc`), calls `phonebox.run('media_prev'|'media_toggle'|'media_next')` on media controls.
  - `home-telemetry.html`: `state` (`pc`, `ping`), calls `phonebox.goto('system')` on tap.
  - `home-ai.html`: `push` (`qbit`, `agyquotas`, `opencodekeys`, `tokenusage`), cycles AGY rings+tokens & OpenCode Zen pool (auto 8s + tap-to-hold 20s).

- [ ] **Step 1: Write failing widget verification tests in `~/.config/PhoneBox/ui/tests/test_widgets.py`**

Tests check for every widget file (`home-clock.html`, `home-context.html`, `home-telemetry.html`, `home-ai.html`):
1. `node --check` passes on extracted `<script>` + `shared.js` combined.
2. Zero occurrences of `backdrop-filter`.
3. `innerHTML` assignments use `esc(...)` for dynamic text (`notif`, `agentwork`, `media`, `qbit`, `agyquotas`, `opencodekeys`).
4. Node VM smoke test simulating `window.phonebox` delivering empty/null payloads AND malicious `<img src=x onerror=alert(1)>` strings confirms zero uncaught exceptions and escaped HTML output (`&lt;img`).

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m unittest discover -s ~/.config/PhoneBox/ui/tests -p "test_widgets.py" -v`
Expected: FAIL because widget HTML files do not exist yet.

- [ ] **Step 3: Author the 4 Home HTML widgets**

- `home-clock.html`: Clean hierarchy — top meta bar (Date + City/Temp weather pill + Vivo Battery SVG pill), center hero `HH:MM` + dimmed `:ss` + accent `AM/PM`, bottom hairline footer with latest `AGY`/`OC` shell badge, status (`RUN`/`OK`/`ERR`), relative time, and truncated command (tapping footer navigates to `'system'`).
- `home-context.html`: Priority-ranked context card:
  - Optional top transient notification bar (`push.notif.active === true`, dismisses on expiry or tap).
  - Active `agentwork.items` (up to 2 clean cards with tool badge, workspace/away indicator, progress & result summary).
  - Else active `state.media` (track title, artist/album, progress bar, Prev / Play-Pause / Next buttons wired to `phonebox.run('media_prev' | 'media_toggle' | 'media_next')`).
  - Else calm idle state (weather conditions + humidity/wind, today's total tokens, PC uptime).
- `home-telemetry.html`: Single unified 4-column telemetry bar (CPU % + °C, RAM used/total GB + swap pill if >0.05G, Net `↓/↑`, Ping ms) backed by a lightweight SVG CPU sparkline (30 samples) and tapping navigates to `'system'`.
- `home-ai.html`: qBittorrent progress card when `qbit.running && qbit.active > 0` (or `qbit.torrents.length > 0` when `qbit.running`), otherwise smooth 2-slide switcher (8s auto-rotate, tap toggles and pauses 20s):
  - Slide A: AGY account quota rings (`5h` + `W`) paired with a compact 1D / 7D / Cache% token summary bar (`AGY` + `OC` + `TOTAL`).
  - Slide B: OpenCode Zen 7-key slot strip (`*slot suffix`, daily count, latency, cooldown state).

- [ ] **Step 4: Run `test_widgets.py` to verify all checks pass**

Run: `python3 -m unittest discover -s ~/.config/PhoneBox/ui/tests -p "test_widgets.py" -v`
Expected: PASS.

---

### Task 4: System & Deck Page (`sys-overview.html`, `processes`, `shortcuts`) + Focus & Media Page

**Files:**
- Create: `~/.config/PhoneBox/ui/widgets/sys-overview.html`
- Modify: `~/.config/PhoneBox/ui/tests/test_widgets.py` (include `sys-overview.html`)
- Modify: `~/.config/PhoneBox/ui/tests/test_build_config.py` (test real `UI_DIR` full `build_config()` end-to-end)

**Interfaces:**
- `sys-overview.html` consumes `state` (`pc`, `ping`) and `push` (`nebula`).
- `build_config.py` produces Page 2 (`system`: `sys-overview` `(0,0,5,3)`, `processes` `(5,0,7,3)`, `shortcuts` `(0,3,12,3)` with `columns: 6` and explicit 12 `ids`) and Page 3 (`media`: `media` `(0,0,8,6)`, `clock` `(8,0,4,2)`, `forecast` `(8,2,4,4)`).

- [ ] **Step 1: Add `sys-overview.html` assertions to `test_widgets.py` and real-tree assertion to `test_build_config.py`**

Run: `python3 -m unittest discover -s ~/.config/PhoneBox/ui/tests -v`
Expected: FAIL with missing `sys-overview.html`.

- [ ] **Step 2: Author `~/.config/PhoneBox/ui/widgets/sys-overview.html`**

Clean Linux host breakdown: CPU load + temp (`°C`) + short CPU model name, RAM & Swap progress bars (`fmtGb`), `/` Disk bar (`usedGb / totalGb`), Network `↓/↑` + Ping (`ms` + `lossPct`), Intel GPU clock (`MHz`) and PC uptime (`fmtUptime`). Uses `esc()` and handles `null` GPU fields gracefully. Also add `test_build_config_real_ui_tree` to `test_build_config.py` calling `build_config(..., UI_DIR)` against all 5 compiled widget files.

- [ ] **Step 3: Run full unit test suite across all tests**

Run: `python3 -m unittest discover -s ~/.config/PhoneBox/ui/tests -v`
Expected: PASS (all bridge, compiler, widget syntax, null-payload, and XSS checks pass).

---

### Task 5: Backup, Apply Live Config, Restart Bridge & Verify on Device

**Files:**
- Backup: `~/.config/PhoneBox/backups/config.json.pre-overhaul.bak`
- Update via API: `~/.config/PhoneBox/config.json` (via `build_config.py --apply`)
- Run: `~/.local/bin/phonebox-sync-theme`, `systemctl --user restart phonebox-pc-bridge.service`

- [ ] **Step 1: Create timestamped backup of current `config.json`**

Run: `mkdir -p ~/.config/PhoneBox/backups && cp ~/.config/PhoneBox/config.json ~/.config/PhoneBox/backups/config.json.pre-overhaul.bak`
Expected: Backup exists and matches original size.

- [ ] **Step 2: Run `build_config.py --apply`, `phonebox-sync-theme`, and restart `phonebox-pc-bridge.service`**

Run:
```bash
python3 ~/.config/PhoneBox/ui/build_config.py --apply
~/.local/bin/phonebox-sync-theme
systemctl --user restart phonebox-pc-bridge.service
sleep 3
```
Expected: `build_config.py --apply` exits 0 with HTTP 200; `phonebox-sync-theme` exits 0; `systemctl --user is-active phonebox-pc-bridge.service` prints `active`.

- [ ] **Step 3: Verify live API state, pushed keys, and device display via ADB**

Run:
```bash
curl -s http://127.0.0.1:8765/api/settings | python3 -c 'import json,sys; d=json.load(sys.stdin); print("theme:", d["display"]["theme"], "pageBar:", d["display"]["pageBar"], "pages:", [(p["id"], len(p["widgets"])) for p in d["pages"]], "shortcuts:", len(d["shortcuts"]))'
python3 -c 'import json; d=json.load(open("/home/zenith/.config/PhoneBox/data.json")); print("push keys:", sorted(d.keys()), "nebula:", d.get("nebula",{}).get("Data",{}).get("ok"))'
```
Capture live screenshots on Vivo 1951 (`192.168.1.36:5555`) for pages 1, 2, 3 via `/api/goto` + `adb exec-out screencap -p` (delegated to a read-only subagent or inspected cleanly for layout clipping/contrast) and return to page 0 (`home`).
Expected: All 3 pages render cleanly with zero clipped text, accurate live data, legible contrast, and functioning page swipes.
