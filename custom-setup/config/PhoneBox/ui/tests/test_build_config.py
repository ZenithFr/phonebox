import copy
import http.server
import inspect
import json
import sys
import tempfile
import threading
import unittest
from pathlib import Path

UI_DIR = Path("/home/zenith/.config/PhoneBox/ui")

if str(UI_DIR) not in sys.path:
    sys.path.insert(0, str(UI_DIR))

WIDGET_NAMES = (
    "home-clock.html",
    "home-context.html",
    "home-telemetry.html",
    "home-ai.html",
    "sys-overview.html",
    "sys-procs.html",
    "sys-chart-cpu.html",
    "sys-chart-net.html",
    "media-focus.html",
    "client-clock.html",
)

FORBIDDEN_GNOME_CMDS = (
    "x-terminal-emulator",
    "gnome-control-center",
    "gnome-system-monitor",
)

PRESERVED_NON_UI_KEYS = {
    "lan": {"enabled": True, "port": 8765},
    "weather": {"city": "Seoul", "unit": "C"},
    "night": {"enabled": True, "start": "23:00", "end": "07:00"},
    "claude": {"enabled": True, "tokenLimit": 50000},
    "antigravity": {"enabled": True, "port": 9001},
    "rules": [{"id": "r1", "enabled": True}],
    "controls": {"brightness": True, "volume": True},
    "codexBar": {"enabled": False},
    "charge": {"limit": 80},
    "photos": {"dir": "/home/zenith/Pictures", "intervalSec": 30},
    "cameras": [{"name": "front", "url": "rtsp://example"}],
    "homeAssistant": {"url": "http://ha.local:8123", "token": "secret"},
    "obs": {"host": "127.0.0.1", "port": 4455},
    "discord": {"webhook": "https://discord.invalid/hook"},
    "mqtt": {"broker": "127.0.0.1", "topic": "phonebox/#"},
    "phoneMic": {"enabled": False},
    "ignoredDeviceSerials": ["ABC123"],
    "libreHardwareMonitorPort": 8085,
    "nvidiaSmi": False,
    "ping": {"host": "1.1.1.1"},
    "updates": {"autoCheck": False},
    "stocks": ["AAPL"],
    "workBuddy": {"enabled": False},
    "cursor": {"enabled": False},
    "bridge": {"url": "http://127.0.0.1:8765"},
    "batteries": {"warnPct": 20},
    "pi": {"host": "pi.local"},
    "gentleShell": {"enabled": True},
    "vibe": {"mode": "calm"},
    "llamaSwap": {"port": 8080},
    "opencode": {"enabled": True},
    "phones": [{"serial": "192.168.1.36:5555"}],
    "calendars": [],
    "feeds": [],
    "console": {"enabled": False},
    "steam": {"enabled": False},
    "slack": {"enabled": False},
    "ollama": {"host": "127.0.0.1"},
    "klipper": {"url": "http://printer.local"},
    "bambu": {"enabled": False},
    "octoPrint": {"enabled": False},
}


def _make_temp_ui_dir(root: Path) -> Path:
    ui = root / "ui"
    widgets = ui / "widgets"
    widgets.mkdir(parents=True, exist_ok=True)
    (ui / "shared.css").write_text(":root { --nb-accent: #ae876f; }\n", encoding="utf-8")
    (ui / "shared.js").write_text("function esc(s){return String(s??'');}\n", encoding="utf-8")
    for name in WIDGET_NAMES:
        (widgets / name).write_text(
            f"<!doctype html><html><head><!-- SHARED_CSS --></head>"
            f"<body><div id='w'>{name}</div><!-- SHARED_JS -->"
            f"<script>console.log('{name}');</script></body></html>\n",
            encoding="utf-8",
        )
    return ui


def _make_base_cfg() -> dict:
    cfg = copy.deepcopy(PRESERVED_NON_UI_KEYS)
    cfg["display"] = {
        "theme": "classic",
        "pageBar": "always",
        "artTint": False,
        "accent": "#ae876f",
        "hour12": False,
        "wallpaper": {"dim": 20, "blur": 0},
        "appearance": {"style": "flat", "font": "mono", "radius": 8},
    }
    cfg["pages"] = [{"id": "old", "widgets": []}]
    cfg["shortcuts"] = [{"id": "old", "cmd": "x-terminal-emulator"}]
    return cfg


class TestBuildConfig(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import build_config  # noqa: PLC0415

        cls.mod = build_config

    def test_validate_grid_accepts_valid_packing(self):
        widgets = [
            {"id": "a", "x": 0, "y": 0, "w": 5, "h": 4},
            {"id": "b", "x": 5, "y": 0, "w": 7, "h": 4},
            {"id": "c", "x": 0, "y": 4, "w": 6, "h": 2},
            {"id": "d", "x": 6, "y": 4, "w": 6, "h": 2},
        ]
        self.mod.validate_grid(widgets)

    def test_validate_grid_rejects_invalid_layouts(self):
        bad_cases = [
            ("overlap", [{"x": 0, "y": 0, "w": 6, "h": 3}, {"x": 5, "y": 0, "w": 4, "h": 3}]),
            ("negative_x", [{"x": -1, "y": 0, "w": 2, "h": 2}]),
            ("negative_y", [{"x": 0, "y": -1, "w": 2, "h": 2}]),
            ("zero_w", [{"x": 0, "y": 0, "w": 0, "h": 2}]),
            ("zero_h", [{"x": 0, "y": 0, "w": 2, "h": 0}]),
            ("oob_x", [{"x": 8, "y": 0, "w": 5, "h": 2}]),
            ("oob_y", [{"x": 0, "y": 4, "w": 4, "h": 3}]),
        ]
        for label, widgets in bad_cases:
            with self.subTest(case=label):
                with self.assertRaises(ValueError):
                    self.mod.validate_grid(widgets)

    def test_build_config_preserves_keys_and_enforces_ui_contract(self):
        with tempfile.TemporaryDirectory() as tmp:
            ui_dir = _make_temp_ui_dir(Path(tmp))
            base_cfg = _make_base_cfg()
            snapshot = copy.deepcopy(base_cfg)

            built = self.mod.build_config(base_cfg, str(ui_dir))

            # Input dict not mutated
            self.assertEqual(base_cfg, snapshot)

            # All non-UI / sensitive keys preserved verbatim (rules preserves existing items + appends media rule)
            for key, expected_val in PRESERVED_NON_UI_KEYS.items():
                self.assertIn(key, built)
                if key == "rules":
                    self.assertIn(expected_val[0], built["rules"])
                    media_rules = [r for r in built["rules"] if r.get("id") == "media-focus-auto"]
                    self.assertEqual(len(media_rules), 1)
                    self.assertIs(media_rules[0]["enabled"], False)
                    self.assertEqual(media_rules[0]["when"], "media-playing")
                    self.assertEqual(media_rules[0]["then"], "goto")
                    self.assertEqual(media_rules[0]["page"], "media")
                    self.assertIs(media_rules[0]["whileActive"], True)
                else:
                    self.assertEqual(built[key], expected_val, msg=f"Key {key} modified")

            # Monochrome Noir Display rules + manual page navigation
            disp = built["display"]
            self.assertEqual(disp["theme"], "amoled")
            self.assertEqual(disp["accent"], "#ffffff")
            self.assertEqual(disp["pageBar"], "auto")
            self.assertIs(disp["artTint"], False)
            self.assertEqual(disp["touchGraceSec"], 0)
            self.assertEqual(disp["standby"], "data")
            self.assertEqual(disp["standbyGraceSec"], 20)
            self.assertIs(disp["nightWhenUnreachable"], True)
            self.assertEqual(disp["unreachableNightDelayMin"], 1)
            self.assertIs(disp["rotationEnabled"], False)
            self.assertEqual(disp["idleReturnSec"], 0)
            self.assertIs(disp["noShadows"], True)
            self.assertEqual(disp["rotationSec"], 18)
            self.assertEqual(disp["rotationPages"], ["home", "system"])
            self.assertEqual(disp["wallpaper"], {"dim": 92, "blur": 0})
            self.assertEqual(
                disp["appearance"],
                {
                    "style": "cards",
                    "font": "custom",
                    "radius": 14,
                    "gap": 12,
                    "padding": 12,
                    "pagePadding": 14,
                },
            )
            # Unrelated display settings preserved
            self.assertIs(disp["hour12"], False)

            # Pages
            pages = built["pages"]
            self.assertEqual([p["id"] for p in pages], ["home", "system", "media", "clock"])
            for page in pages:
                self.assertTrue(page["enabled"])
                self.mod.validate_grid(page["widgets"])
                for w in page["widgets"]:
                    if w["type"] == "html":
                        opts = w["options"]
                        self.assertIs(opts.get("swipe"), True)
                        self.assertIs(opts.get("transparent"), False)
                        self.assertIn("--nb-accent: #ae876f;", opts.get("html", ""))
                        self.assertIn("function esc(s)", opts.get("html", ""))
                    if w["type"] == "chart":
                        metrics = w.get("options", {}).get("metrics", [])
                        self.assertNotIn("gpu", metrics)

            # Zero shortcuts / quick buttons (ghost-touch safe dashboard)
            self.assertEqual(built["shortcuts"], [])
            self.assertTrue(
                all(w["type"] != "shortcuts" for p in pages for w in p["widgets"]),
                "No shortcuts widget should exist on any page",
            )

            # Page 2 (system): pure B&W passive telemetry dashboard
            sys_page = pages[1]
            sys_by_id = {w["id"]: w for w in sys_page["widgets"]}
            self.assertEqual(sys_by_id["sys-overview"]["type"], "html")
            self.assertEqual(sys_by_id["sys-procs"]["type"], "html")
            self.assertEqual(sys_by_id["sys-chart-cpu"]["type"], "html")
            self.assertEqual(sys_by_id["sys-chart-net"]["type"], "html")

            # Page 3 (media): passive visual focus & media
            media_page = pages[2]
            media_by_id = {w["id"]: w for w in media_page["widgets"]}
            self.assertEqual(media_by_id["media-focus"]["type"], "html")
            self.assertEqual(
                (
                    media_by_id["media-focus"]["x"],
                    media_by_id["media-focus"]["y"],
                    media_by_id["media-focus"]["w"],
                    media_by_id["media-focus"]["h"],
                ),
                (0, 0, 8, 6),
            )
            self.assertIs(media_by_id["media-focus"]["options"]["swipe"], True)
            self.assertIs(media_by_id["media-focus"]["options"]["transparent"], False)
            self.assertEqual(media_by_id["clock"]["type"], "clock")
            self.assertEqual(media_by_id["forecast"]["type"], "forecast")

            # Page 4 (clock): standalone client-only clock page
            clock_page = pages[3]
            self.assertEqual(len(clock_page["widgets"]), 1)
            self.assertEqual(clock_page["widgets"][0]["id"], "client-clock")
            self.assertEqual(
                (
                    clock_page["widgets"][0]["x"],
                    clock_page["widgets"][0]["y"],
                    clock_page["widgets"][0]["w"],
                    clock_page["widgets"][0]["h"],
                ),
                (0, 0, 12, 6),
            )

    def test_apply_config_reads_version_and_retries_on_409(self):
        with tempfile.TemporaryDirectory() as tmp:
            ui_dir = _make_temp_ui_dir(Path(tmp))
            base_cfg = _make_base_cfg()

            state = {
                "version": "1",
                "get_count": 0,
                "put_versions": [],
                "stored": copy.deepcopy(base_cfg),
            }

            class Handler(http.server.BaseHTTPRequestHandler):
                def log_message(self, fmt, *args):
                    pass

                def do_GET(self):
                    if self.path != "/api/settings":
                        self.send_response(404)
                        self.end_headers()
                        return
                    state["get_count"] += 1
                    body = json.dumps(state["stored"]).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("X-Config-Version", state["version"])
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)

                def do_PUT(self):
                    if self.path != "/api/settings":
                        self.send_response(404)
                        self.end_headers()
                        return
                    length = int(self.headers.get("Content-Length", "0"))
                    raw = self.rfile.read(length)
                    ver = self.headers.get("X-Config-Version")
                    state["put_versions"].append(ver)
                    if len(state["put_versions"]) == 1:
                        # Simulate concurrent config update requiring 409 retry-rebuild
                        state["version"] = "2"
                        state["stored"]["lan"]["port"] = 9999
                        self.send_response(409)
                        self.end_headers()
                        self.wfile.write(b'{"error":"conflict"}')
                        return
                    if ver != state["version"]:
                        self.send_response(409)
                        self.end_headers()
                        return
                    state["stored"] = json.loads(raw.decode("utf-8"))
                    resp = b'{"ok":true}'
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(resp)))
                    self.end_headers()
                    self.wfile.write(resp)

            server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
            port = server.server_address[1]
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                base_url = f"http://127.0.0.1:{port}"
                sig = inspect.signature(self.mod.apply_config)
                first_param = next(iter(sig.parameters.keys()))
                if first_param in ("ui_dir", "dir", "path"):
                    self.mod.apply_config(str(ui_dir), base_url=base_url)
                else:
                    self.mod.apply_config(
                        lambda live: self.mod.build_config(live, str(ui_dir)),
                        base_url=base_url,
                    )
            finally:
                server.shutdown()
                server.server_close()

            self.assertEqual(state["get_count"], 2)
            self.assertEqual(state["put_versions"], ["1", "2"])
            # Verify rebuild used the refreshed GET payload from after the 409
            self.assertEqual(state["stored"]["lan"]["port"], 9999)
            self.assertEqual(state["stored"]["display"]["theme"], "amoled")
            self.assertEqual(state["stored"]["display"]["accent"], "#ffffff")


if __name__ == "__main__":
    unittest.main()
