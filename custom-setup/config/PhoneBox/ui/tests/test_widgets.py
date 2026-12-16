import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

UI_DIR = Path("/home/zenith/.config/PhoneBox/ui")
WIDGETS_DIR = UI_DIR / "widgets"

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

SCRIPT_RE = re.compile(r"<script\b[^>]*>(.*?)</script>", re.IGNORECASE | re.DOTALL)
ID_ATTR_RE = re.compile(r"""\bid\s*=\s*["']([^"']+)["']""", re.IGNORECASE)
BACKDROP_RE = re.compile(r"backdrop-filter", re.IGNORECASE)
INNER_HTML_RE = re.compile(r"\.innerHTML\b")

NODE_VM_RUNNER = r"""
const fs = require("fs");
const vm = require("vm");

const input = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const scriptCode = fs.readFileSync(input.scriptPath, "utf8");

function makeElement(id) {
  const attrs = {};
  const styleStore = {};
  const listeners = {};
  const classes = new Set();
  const el = {
    tagName: "DIV",
    nodeType: 1,
    id: id || "",
    innerHTML: "",
    textContent: "",
    innerText: "",
    value: "",
    className: "",
    dataset: {},
    children: [],
    childNodes: [],
    parentNode: null,
    ownerDocument: null,
    firstChild: null,
    nextSibling: null,
    clientWidth: 320,
    clientHeight: 140,
    style: new Proxy(styleStore, {
      get(target, prop) {
        if (prop === "setProperty") return (k, v) => { target[k] = String(v); };
        if (prop === "getPropertyValue") return (k) => target[k] || "";
        return target[prop] || "";
      },
      set(target, prop, val) {
        target[prop] = String(val);
        return true;
      },
    }),
    classList: {
      add: (...xs) => xs.forEach((x) => classes.add(x)),
      remove: (...xs) => xs.forEach((x) => classes.delete(x)),
      toggle: (x, force) => {
        if (force === undefined) {
          if (classes.has(x)) { classes.delete(x); return false; }
          classes.add(x); return true;
        }
        if (force) classes.add(x); else classes.delete(x);
        return !!force;
      },
      contains: (x) => classes.has(x),
    },
    setAttribute: (k, v) => { attrs[k] = String(v); },
    getAttribute: (k) => (k in attrs ? attrs[k] : null),
    removeAttribute: (k) => { delete attrs[k]; },
    addEventListener: (ev, fn) => {
      listeners[ev] = listeners[ev] || [];
      listeners[ev].push(fn);
    },
    removeEventListener: () => {},
    dispatchEvent: (ev) => {
      const list = listeners[ev && ev.type ? ev.type : ev] || [];
      list.forEach((fn) => fn(ev));
    },
    appendChild: (c) => { el.children.push(c); if (c) c.parentNode = el; return c; },
    removeChild: (c) => c,
    insertBefore: (c) => { el.children.push(c); return c; },
    replaceChildren: (...cs) => { el.children = cs; },
    querySelector: () => null,
    querySelectorAll: () => [],
    getElementsByTagName: () => [],
    closest: () => null,
    getContext: () => null,
    getBoundingClientRect: () => ({ left: 0, top: 0, width: 320, height: 140 }),
    _attrs: attrs,
  };
  return el;
}

const byId = Object.create(null);
for (const id of input.ids || []) {
  byId[id] = makeElement(id);
}

const docListeners = {};
const docEl = makeElement("html");
const bodyEl = makeElement("body");
const handlers = Object.create(null);
const runs = [];
const gotos = [];

const documentObj = {
  documentElement: docEl,
  body: bodyEl,
  readyState: "complete",
  visibilityState: "visible",
  activeElement: null,
  getElementById: (id) => (Object.prototype.hasOwnProperty.call(byId, id) ? byId[id] : null),
  querySelector: (sel) => {
    if (sel && sel.startsWith("#")) {
      const id = sel.slice(1);
      return Object.prototype.hasOwnProperty.call(byId, id) ? byId[id] : null;
    }
    return null;
  },
  querySelectorAll: () => [],
  getElementsByTagName: () => [],
  createElement: (tag) => {
    const node = makeElement(tag);
    node.tagName = String(tag || "div").toUpperCase();
    node.ownerDocument = documentObj;
    return node;
  },
  createElementNS: (_ns, tag) => {
    const node = makeElement(tag);
    node.tagName = String(tag || "svg");
    node.ownerDocument = documentObj;
    return node;
  },
  createTextNode: (txt) => ({ nodeType: 3, nodeValue: String(txt), textContent: String(txt) }),
  addEventListener: (ev, fn) => {
    docListeners[ev] = docListeners[ev] || [];
    docListeners[ev].push(fn);
  },
  removeEventListener: () => {},
};
docEl.ownerDocument = documentObj;
bodyEl.ownerDocument = documentObj;

const phoneboxObj = {
  on: (ev, fn) => {
    handlers[ev] = handlers[ev] || [];
    handlers[ev].push(fn);
  },
  run: (id, val) => runs.push([id, val]),
  goto: (page) => gotos.push(page),
};

const sandbox = {
  console,
  Math,
  Date,
  JSON,
  Object,
  Array,
  Number,
  String,
  Boolean,
  RegExp,
  Promise,
  Error,
  Map,
  Set,
  WeakMap,
  WeakSet,
  Symbol,
  Float32Array,
  Uint16Array,
  Uint32Array,
  Int32Array,
  Uint8Array,
  ArrayBuffer,
  DataView,
  parseInt,
  parseFloat,
  isNaN,
  isFinite,
  encodeURIComponent,
  decodeURIComponent,
  location: { protocol: "https:" },
  HTMLElement: function(){},
  SVGElement: function(){},
  Element: function(){},
  Node: function(){},
  Text: function(){},
  customElements: { get: () => true, define: () => {} },
  MutationObserver: function(){ return { observe: () => {}, disconnect: () => {} }; },
  ResizeObserver: function(){ return { observe: () => {}, unobserve: () => {}, disconnect: () => {} }; },
  MessageChannel: function(){ return { port1: { onmessage: null }, port2: { postMessage: () => {} } }; },
  matchMedia: () => ({ matches: false, addEventListener: () => {}, removeEventListener: () => {} }),
  queueMicrotask: () => {},
  performance: { now: () => Date.now() },
  document: documentObj,
  phonebox: phoneboxObj,
  navigator: input.noBattery
    ? { userAgent: "node" }
    : {
        userAgent: "node",
        getBattery: () =>
          Promise.resolve({
            level: 0.85,
            charging: false,
            addEventListener: () => {},
          }),
      },
  getComputedStyle: () => ({ width: "320", height: "140", getPropertyValue: () => "" }),
  setInterval: () => 1,
  clearInterval: () => {},
  setTimeout: () => 1,
  clearTimeout: () => {},
  requestAnimationFrame: () => 1,
  cancelAnimationFrame: () => {},
  addEventListener: () => {},
  removeEventListener: () => {},
};
sandbox.window = sandbox;
sandbox.self = sandbox;
sandbox.globalThis = sandbox;

const ctx = vm.createContext(sandbox);
vm.runInContext(scriptCode, ctx, { filename: input.name || "widget.js" });

for (const fn of docListeners["DOMContentLoaded"] || []) {
  fn();
}

for (const step of input.events || []) {
  const list = handlers[step.event] || [];
  for (const fn of list) {
    fn(step.payload);
  }
}

const domSnapshot = {};
for (const [id, el] of Object.entries(byId)) {
  domSnapshot[id] = {
    innerHTML: el.innerHTML,
    textContent: el.textContent,
    innerText: el.innerText,
    attrs: el._attrs,
  };
}
domSnapshot.__body = {
  innerHTML: bodyEl.innerHTML,
  textContent: bodyEl.textContent,
};

process.stdout.write(
  JSON.stringify({
    dom: domSnapshot,
    runs,
    gotos,
    cssVars: docEl.style,
  })
);
"""


def _extract_scripts(html_text: str) -> str:
    blocks = SCRIPT_RE.findall(html_text)
    return "\n\n".join(blocks)


def _extract_ids(html_text: str) -> list[str]:
    return sorted(set(ID_ATTR_RE.findall(html_text)))


def _run_node_vm(
    compiled_html: str,
    widget_name: str,
    events: list[dict],
    no_battery: bool = False,
) -> dict:
    script_code = _extract_scripts(compiled_html)
    ids = _extract_ids(compiled_html)
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        script_path = tmp_dir / f"{widget_name}.js"
        runner_path = tmp_dir / "runner.js"
        spec_path = tmp_dir / "input.json"
        script_path.write_text(script_code, encoding="utf-8")
        runner_path.write_text(NODE_VM_RUNNER, encoding="utf-8")
        spec_path.write_text(
            json.dumps(
                {
                    "name": widget_name,
                    "scriptPath": str(script_path),
                    "ids": ids,
                    "events": events,
                    "noBattery": no_battery,
                }
            ),
            encoding="utf-8",
        )
        proc = subprocess.run(
            ["node", str(runner_path), str(spec_path)],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        if proc.returncode != 0:
            raise AssertionError(
                f"Node VM failed for {widget_name} (rc={proc.returncode}):\n"
                f"STDOUT: {proc.stdout}\nSTDERR: {proc.stderr}"
            )
        return json.loads(proc.stdout)


def _collect_dom_strings(dom: dict) -> tuple[str, str]:
    inner_parts = []
    text_parts = []
    for node in dom.values():
        if isinstance(node, dict):
            inner_parts.append(str(node.get("innerHTML") or ""))
            text_parts.append(str(node.get("textContent") or ""))
            text_parts.append(str(node.get("innerText") or ""))
    return "\n".join(inner_parts), "\n".join(text_parts)


class TestWidgets(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import build_config  # noqa: PLC0415

        cls.build_config_mod = build_config
        cls.shared_css = (UI_DIR / "shared.css").read_text(encoding="utf-8")
        cls.shared_js = (UI_DIR / "shared.js").read_text(encoding="utf-8")

    def _compile_real_widget(self, name: str) -> str:
        widget_path = WIDGETS_DIR / name
        self.assertTrue(widget_path.is_file(), f"Missing widget file: {widget_path}")
        return self.build_config_mod.compile_widget_html(
            str(widget_path), self.shared_css, self.shared_js
        )

    def test_no_backdrop_filter_anywhere(self):
        self.assertIsNone(
            BACKDROP_RE.search(self.shared_css),
            "shared.css must not use backdrop-filter",
        )
        for name in WIDGET_NAMES:
            with self.subTest(widget=name):
                raw = (WIDGETS_DIR / name).read_text(encoding="utf-8")
                self.assertIsNone(
                    BACKDROP_RE.search(raw),
                    f"{name} must not use backdrop-filter",
                )

    def test_node_check_and_innerhtml_uses_esc(self):
        for name in WIDGET_NAMES:
            with self.subTest(widget=name):
                compiled = self._compile_real_widget(name)
                script_code = _extract_scripts(compiled)
                self.assertTrue(script_code.strip(), f"{name} has empty scripts")

                raw_widget = (WIDGETS_DIR / name).read_text(encoding="utf-8")
                raw_widget_js = _extract_scripts(raw_widget)
                if INNER_HTML_RE.search(raw_widget_js):
                    self.assertIn(
                        "esc(",
                        raw_widget_js,
                        f"{name} uses innerHTML and must escape dynamic strings with esc()",
                    )

                with tempfile.TemporaryDirectory() as tmp:
                    js_file = Path(tmp) / f"{name}.js"
                    js_file.write_text(script_code, encoding="utf-8")
                    proc = subprocess.run(
                        ["node", "--check", str(js_file)],
                        capture_output=True,
                        text=True,
                        timeout=10,
                        check=False,
                    )
                    self.assertEqual(
                        proc.returncode,
                        0,
                        msg=f"node --check failed for {name}:\n{proc.stderr}",
                    )

    def test_widgets_cold_start_null_and_empty_payloads(self):
        null_events = [
            {"event": "state", "payload": {}},
            {"event": "state", "payload": {"pc": None, "media": None, "ping": None}},
            {"event": "push", "payload": {}},
            {
                "event": "push",
                "payload": {
                    "nebula": None,
                    "notif": None,
                    "weather": None,
                    "agentwork": None,
                    "qbit": None,
                    "agyquotas": None,
                    "tokenusage": None,
                    "opencodekeys": None,
                    "phonebat": None,
                },
            },
            {"event": "weather", "payload": None},
            {"event": "weather", "payload": {}},
        ]
        for name in WIDGET_NAMES:
            with self.subTest(widget=name):
                compiled = self._compile_real_widget(name)
                res = _run_node_vm(compiled, name, null_events, no_battery=True)
                self.assertIsInstance(res["dom"], dict)

    def test_widgets_xss_payload_escaping(self):
        xss = "<img src=x onerror=alert(1)>"
        xss_events = [
            {
                "event": "push",
                "payload": {
                    "nebula": {
                        "data": {
                            "ok": True,
                            "colors": {"background": "#14110f", "accent": "#ae876f"},
                        }
                    },
                    "phonebat": {"data": {"ok": True, "level": 80, "charging": False}},
                    "weather": {
                        "data": {
                            "ok": True,
                            "city": xss,
                            "temp": 21,
                            "unit": "C",
                            "humidity": 45,
                            "wind": 4,
                            "icon": "☀️",
                            "label": xss,
                        }
                    },
                    "notif": {
                        "data": {
                            "active": True,
                            "app": xss,
                            "summary": xss,
                            "body": xss,
                            "expiresAt": 9999999999,
                        }
                    },
                    "agentwork": {
                        "data": {
                            "active": True,
                            "movedAway": True,
                            "activeWs": 2,
                            "items": [
                                {
                                    "tool": "opencode",
                                    "status": "running",
                                    "title": xss,
                                    "progress": xss,
                                    "result": xss,
                                    "ws": 2,
                                    "away": True,
                                    "updatedAt": 1700000000,
                                }
                            ],
                            "latestShell": {
                                "tool": "agy",
                                "status": "ok",
                                "command": xss,
                                "summary": xss,
                                "at": 1700000000,
                            },
                        }
                    },
                    "qbit": {
                        "data": {
                            "running": True,
                            "total": 1,
                            "active": 1,
                            "dlSpeed": 2048,
                            "upSpeed": 512,
                            "torrents": [
                                {
                                    "name": xss,
                                    "progress": 0.5,
                                    "dlspeed": 2048,
                                    "upspeed": 512,
                                    "eta": 60,
                                    "state": "downloading",
                                    "size": 4096,
                                    "downloaded": 2048,
                                }
                            ],
                        }
                    },
                    "agyquotas": {
                        "data": {
                            "accounts": [
                                {
                                    "name": xss,
                                    "fullName": xss,
                                    "active": True,
                                    "status": "ok",
                                    "fiveHour": 80,
                                    "weekly": 90,
                                    "pct": 80,
                                }
                            ]
                        }
                    },
                    "tokenusage": {
                        "data": {
                            "agy": {"d1": {"in": 100, "out": 50, "cache": 25, "total": 175}},
                            "opencode": {"d1": {"in": 100, "out": 50, "cache": 25, "total": 175}},
                            "total": {
                                "d1": {"in": 200, "out": 100, "cache": 50, "total": 350},
                                "d7": {"in": 2000, "out": 1000, "cache": 500, "total": 3500},
                            },
                        }
                    },
                    "opencodekeys": {
                        "data": {
                            "activeSlot": 1,
                            "totalKeys": 1,
                            "activeSuffix": xss,
                            "activeDaily": 10,
                            "activeLatMs": 120,
                            "dailyTotal": 10,
                            "busySessions": 0,
                            "keys": [
                                {
                                    "slot": 1,
                                    "suffix": xss,
                                    "active": True,
                                    "daily": 10,
                                    "ok": 5,
                                    "fail": 0,
                                    "coolUntil": 0,
                                    "latMs": 120,
                                    "lastStatus": "200",
                                    "state": "ok",
                                }
                            ],
                        }
                    },
                    "topprocs": {
                        "data": {
                            "ok": True,
                            "total": 42,
                            "items": [{"name": xss, "cpu": 12.5, "rssMb": 256}],
                        }
                    },
                },
            },
            {
                "event": "state",
                "payload": {
                    "host": xss,
                    "pc": {
                        "cpu": 35,
                        "cpuTemp": 58,
                        "cpuName": xss,
                        "ramUsedGb": 8.2,
                        "ramTotalGb": 16.0,
                        "swapUsedGb": 0.5,
                        "swapTotalGb": 4.0,
                        "disks": [{"name": xss, "usedGb": 100, "totalGb": 500}],
                        "netDownBps": 12000,
                        "netUpBps": 3000,
                        "uptimeSec": 7200,
                        "gpu": {
                            "name": xss,
                            "clock": 350,
                            "util": None,
                            "temp": 50,
                            "vendor": "intel",
                            "integrated": True,
                        },
                    },
                    "ping": {"host": "1.1.1.1", "ms": 12, "avgMs": 14, "lossPct": 0},
                    "media": {
                        "title": xss,
                        "artist": xss,
                        "album": xss,
                        "app": "Spotify",
                        "playing": True,
                        "status": "Playing",
                        "positionSec": 30,
                        "durationSec": 180,
                    },
                },
            },
        ]
        innerhtml_widgets = {"home-context.html", "home-ai.html", "sys-procs.html"}
        for name in WIDGET_NAMES:
            with self.subTest(widget=name):
                compiled = self._compile_real_widget(name)
                res = _run_node_vm(compiled, name, xss_events)
                all_inner, all_text = _collect_dom_strings(res["dom"])
                self.assertNotIn(
                    "<img",
                    all_inner.lower(),
                    f"{name} rendered unescaped <img into innerHTML",
                )
                if name in innerhtml_widgets:
                    self.assertIn(
                        "&lt;img",
                        all_inner,
                        f"{name} should contain escaped &lt;img in innerHTML",
                    )
                else:
                    self.assertTrue(
                        ("&lt;img" in all_inner) or ("<img" in all_text),
                        f"{name} should render escaped innerHTML or safe textContent",
                    )

    def test_home_context_ignores_bell_pseudo_media_track(self):
        compiled = self._compile_real_widget("home-context.html")
        res_pseudo = _run_node_vm(
            compiled,
            "home-context.html",
            [
                {
                    "event": "state",
                    "payload": {
                        "media": {
                            "title": "PseudoBellNotifTrack",
                            "artist": "NotifyBot",
                            "album": "Alerts",
                            "app": "\U0001f514 Discord",
                            "playing": True,
                            "status": "Playing",
                            "positionSec": 1,
                            "durationSec": 10,
                        }
                    },
                }
            ],
        )
        inner_p, text_p = _collect_dom_strings(res_pseudo["dom"])
        combined_p = inner_p + "\n" + text_p
        self.assertNotIn("PseudoBellNotifTrack", combined_p)

        res_real = _run_node_vm(
            compiled,
            "home-context.html",
            [
                {
                    "event": "state",
                    "payload": {
                        "media": {
                            "title": "RealMediaSong",
                            "artist": "RealArtist",
                            "album": "RealAlbum",
                            "app": "Spotify",
                            "playing": True,
                            "status": "Playing",
                            "positionSec": 10,
                            "durationSec": 200,
                        }
                    },
                }
            ],
        )
        inner_r, text_r = _collect_dom_strings(res_real["dom"])
        self.assertIn("RealMediaSong", inner_r + "\n" + text_r)

    def test_home_context_now_playing_is_pure_visual_without_buttons(self):
        raw = (WIDGETS_DIR / "home-context.html").read_text(encoding="utf-8")
        self.assertNotIn("<button", raw.lower())
        self.assertNotIn("data-act", raw.lower())

        compiled = self._compile_real_widget("home-context.html")
        res = _run_node_vm(
            compiled,
            "home-context.html",
            [
                {
                    "event": "state",
                    "payload": {
                        "media": {
                            "title": "VisualTrack",
                            "artist": "VisualArtist",
                            "album": "VisualAlbum",
                            "app": "Spotify",
                            "playing": True,
                            "status": "Playing",
                            "positionSec": 30,
                            "durationSec": 200,
                        }
                    },
                }
            ],
        )
        inner, text = _collect_dom_strings(res["dom"])
        combined = inner + "\n" + text
        self.assertIn("VisualTrack", combined)
        self.assertIn("VisualArtist", combined)
        self.assertIn("0:30", combined)
        self.assertIn("3:20", combined)
        self.assertNotIn("<button", inner.lower())
        self.assertNotIn("data-act", inner.lower())

    def test_media_focus_ignores_bell_pseudo_track_and_has_no_controls(self):
        raw = (WIDGETS_DIR / "media-focus.html").read_text(encoding="utf-8")
        self.assertNotIn("<button", raw.lower())
        self.assertNotIn("<input", raw.lower())
        self.assertNotIn("data-act", raw.lower())

        compiled = self._compile_real_widget("media-focus.html")
        res_pseudo = _run_node_vm(
            compiled,
            "media-focus.html",
            [
                {
                    "event": "state",
                    "payload": {
                        "media": {
                            "title": "PseudoBellNotifTrack",
                            "artist": "NotifyBot",
                            "album": "Alerts",
                            "app": "\U0001f514 Discord",
                            "playing": True,
                            "status": "Playing",
                            "positionSec": 1,
                            "durationSec": 10,
                        }
                    },
                }
            ],
        )
        inner_p, text_p = _collect_dom_strings(res_pseudo["dom"])
        self.assertNotIn("PseudoBellNotifTrack", inner_p + "\n" + text_p)

        res_real = _run_node_vm(
            compiled,
            "media-focus.html",
            [
                {
                    "event": "state",
                    "payload": {
                        "media": {
                            "title": "FocusTrack",
                            "artist": "FocusArtist",
                            "album": "FocusAlbum",
                            "app": "Spotify",
                            "playing": True,
                            "status": "Playing",
                            "positionSec": 45,
                            "durationSec": 210,
                        }
                    },
                }
            ],
        )
        inner_r, text_r = _collect_dom_strings(res_real["dom"])
        combined_r = inner_r + "\n" + text_r
        self.assertIn("FocusTrack", combined_r)
        self.assertIn("FocusArtist", combined_r)
        self.assertIn("0:45", combined_r)
        self.assertIn("3:30", combined_r)
        self.assertNotIn("<button", inner_r.lower())
        self.assertNotIn("<input", inner_r.lower())
        self.assertNotIn("data-act", inner_r.lower())

    def test_home_ai_idle_seeding_qbit_does_not_override_ai_quotas(self):
        compiled = self._compile_real_widget("home-ai.html")
        res_idle = _run_node_vm(
            compiled,
            "home-ai.html",
            [
                {
                    "event": "push",
                    "payload": {
                        "qbit": {
                            "data": {
                                "running": True,
                                "total": 2,
                                "active": 0,
                                "dlSpeed": 0,
                                "upSpeed": 42000,
                                "torrents": [
                                    {
                                        "name": "IdleSeedingDistroISO",
                                        "progress": 1.0,
                                        "dlspeed": 0,
                                        "upspeed": 42000,
                                        "eta": 8640000,
                                        "state": "uploading",
                                        "size": 2000000,
                                        "downloaded": 2000000,
                                    }
                                ],
                            }
                        },
                        "agyquotas": {
                            "data": {
                                "accounts": [
                                    {
                                        "name": "AcctAlpha",
                                        "fullName": "acct-alpha@example.com",
                                        "active": True,
                                        "status": "ok",
                                        "fiveHour": 85,
                                        "weekly": 90,
                                        "pct": 85,
                                    }
                                ]
                            }
                        },
                    },
                }
            ],
        )
        idle_dom = "\n".join(_collect_dom_strings(res_idle["dom"]))
        self.assertNotIn("IdleSeedingDistroISO", idle_dom)
        self.assertIn("AcctAlpha", idle_dom)

        res_active = _run_node_vm(
            compiled,
            "home-ai.html",
            [
                {
                    "event": "push",
                    "payload": {
                        "qbit": {
                            "data": {
                                "running": True,
                                "total": 1,
                                "active": 1,
                                "dlSpeed": 512000,
                                "upSpeed": 0,
                                "torrents": [
                                    {
                                        "name": "ActiveDownloadISO",
                                        "progress": 0.42,
                                        "dlspeed": 512000,
                                        "upspeed": 0,
                                        "eta": 90,
                                        "state": "downloading",
                                        "size": 4000000,
                                        "downloaded": 1680000,
                                    }
                                ],
                            }
                        },
                        "agyquotas": {
                            "data": {
                                "accounts": [
                                    {
                                        "name": "AcctAlpha",
                                        "fullName": "acct-alpha@example.com",
                                        "active": True,
                                        "status": "ok",
                                        "fiveHour": 85,
                                        "weekly": 90,
                                        "pct": 85,
                                    }
                                ]
                            }
                        },
                    },
                }
            ],
        )
        active_dom = "\n".join(_collect_dom_strings(res_active["dom"]))
        self.assertIn("ActiveDownloadISO", active_dom)

    def test_real_ui_dir_end_to_end_build_config(self):
        base_cfg = {
            "lan": {"enabled": True},
            "weather": {"city": "Seoul"},
            "display": {"accent": "#ae876f"},
        }
        built = self.build_config_mod.build_config(base_cfg, str(UI_DIR))
        self.assertEqual(built["lan"], {"enabled": True})
        self.assertEqual(built["weather"], {"city": "Seoul"})
        self.assertEqual(built["display"]["theme"], "amoled")
        self.assertEqual(built["display"]["accent"], "#ffffff")
        self.assertEqual(built["display"]["pageBar"], "auto")
        self.assertEqual(built["display"]["appearance"]["font"], "custom")
        self.assertIs(built["display"]["rotationEnabled"], False)
        self.assertEqual(built["display"]["standby"], "data")
        self.assertEqual([p["id"] for p in built["pages"]], ["home", "system", "media", "clock"])

        html_widgets = []
        for page in built["pages"]:
            self.build_config_mod.validate_grid(page["widgets"], cols=12, rows=6)
            for w in page["widgets"]:
                self.assertNotEqual(w["type"], "shortcuts")
                if w["type"] == "html":
                    html_widgets.append(w)
                    opts = w["options"]
                    self.assertIs(opts["swipe"], True)
                    self.assertIs(opts["transparent"], False)
                    html = opts["html"]
                    self.assertNotIn("<!-- SHARED_CSS -->", html)
                    self.assertNotIn("<!-- SHARED_JS -->", html)
                    self.assertNotIn("<!-- VENDOR_GSAP -->", html)
                    self.assertNotIn("<!-- VENDOR_ANIME -->", html)
                    self.assertNotIn("<!-- VENDOR_THREE -->", html)
                    self.assertNotIn("<!-- VENDOR_BKLIT -->", html)
                    self.assertIsNone(BACKDROP_RE.search(SCRIPT_RE.sub("", html)))
                if w["type"] == "chart":
                    self.assertNotIn("gpu", w.get("options", {}).get("metrics", []))

        self.assertNotIn("iGPU", (WIDGETS_DIR / "sys-overview.html").read_text(encoding="utf-8"))
        self.assertEqual(len(html_widgets), 10)
        self.assertEqual(built["shortcuts"], [])

    def test_home_context_surfaces_hyprland_active_window_in_idle_mode(self):
        compiled = self._compile_real_widget("home-context.html")
        res = _run_node_vm(
            compiled,
            "home-context.html",
            [
                {
                    "event": "push",
                    "payload": {
                        "agentwork": {
                            "data": {
                                "active": False,
                                "activeWs": 4,
                                "wsWindowCount": 3,
                                "activeWindow": {
                                    "class": "kitty",
                                    "title": "htop@zenesis",
                                    "ws": 4,
                                },
                                "items": [],
                            }
                        }
                    },
                }
            ],
        )
        inner, text = _collect_dom_strings(res["dom"])
        combined = inner + "\n" + text
        self.assertIn("WS 4", combined)
        self.assertIn("kitty", combined)
        self.assertIn("htop@zenesis", combined)


if __name__ == "__main__":
    unittest.main()
