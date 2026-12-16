# PhoneBox Complete UI Overhaul — Monochrome Noir HUD Design Spec

**Date:** 2026-12-15 (Revised from 2026-12-14 Spec)
**Target Host:** `zenesis` (Hyprland / Linux) driving Vivo 1951 (`1080×2340` landscape, 480 dpi, Helio P35, WebView 157) via `PhoneBoxAgent` `0.11.5`.

---

## 1. Intent & Why

Transform PhoneBox into a purely passive, glanceable **Monochrome Noir HUD** ("Obsidian Ink") tuned for a ghost-glitched panel locked behind `com.babytouchlock`. Pure `#000000` / `#FFFFFF` high-contrast typography, zero interactive buttons/shortcuts, hands-free page rotation, Clock-to-AOD transitions, standalone offline client clock fallback, and 60Hz Bklit/Three.js/GSAP/Anime.js motion create a crisp desk instrument panel protected against spurious touches.

---

## 2. Goals, Non-Goals & Anti-Goals

### Goals
- **Pure Black & White Monochrome Noir (`amoled` Theme):** `display.theme = "amoled"`, `display.accent = "#ffffff"`, `display.artTint = false`, `display.pageBar = "auto"`, no background wallpaper (removed via `/api/settings/wallpaper` DELETE in `phonebox-sync-theme` monochrome mode), and monochrome tokens pushed via `/api/push/nebula`.
- **Custom Sharp Typography:** Upload [Inter-Regular.ttf](file:///home/zenith/.local/share/fonts/craft-fonts/fonts/inter/Inter-Regular.ttf) via `POST /api/settings/font` (`display.appearance.font = "custom"`).
- **Hands-Free Navigation, AOD Morph & Disconnect Handling:**
  - `display.rotationEnabled = true`, `rotationSec = 18`, `rotationPages = ["home", "system"]`, `touchGraceSec = 0`.
  - **Clock-to-AOD Morph (`push.fullscreen` + `fullscreen-aod` `forSec: 1`):** Triggering AOD runs an `0.8s` GSAP scale/dim morph on `home-clock` / `client-clock` while surrounding HUD tiles fade smoothly before PhoneBox's `#night` overlay engages.
  - **Baby Touch Lock Fullscreen Enforcement (`phonebox-dock`):** Broadcast `com.babytouchlock.LOCK` (not partial `APPLY_SAVED` corner strips), verify `(fillxfill)` / `[0,0][2340,1080]` window coverage continuously, whitelist `com.babytouchlock` in `deviceidle`, and sleep screen cleanly on PC shutdown (`Before=shutdown.target reboot.target sleep.target`).
  - **PC Disconnect / Offline Behavior:** Set `display.standby = "data"` (`standbyGraceSec = 20`) and `nightWhenUnreachable = true` (`unreachableNightDelayMin = 1`) so PhoneBox sleeps automatically when PC goes away. Before sleep (`>10s` without `state`/`push` packets), widgets transition automatically to Page 4 (`clock`, `client-clock.html`), which runs purely client-side and returns to `home` if PC reconnects.
- **Passive 4-Page Architecture (Zero Touch Buttons):**
  1. `home` (**Home**) — daily command HUD (`home-clock`, `home-context`, `home-telemetry`, `home-ai`).
  2. `system` (**System**) — passive host breakdown (`sys-overview`, `sys-procs`, Bklit `sys-chart-cpu` & `sys-chart-net`, no iGPU).
  3. `media` (**Media**) — full-height visual showcase (`media-focus`, native `clock`, 7-day `forecast`).
  4. `clock` (**Clock**) — standalone 100% client-side `client-clock.html` (`Three.js` 60Hz wireframe + local time & battery) for offline/disconnect mode.
- **GSAP + Three.js + Anime.js + Bklit React (60Hz Optimized):**
  - **Bklit React (`bklit.min.js` built from `@kivacore/bklit` + React 18):** Powers smooth 60Hz sliding live telemetry charts (`LiveLineChart`, `LiveLine`, `Grid` with `LIVE_FRAME_COMMIT_MS = 15`, delta lerping, `curveMonotoneX`, zero choppy step snaps) across `home-telemetry.html`, `sys-chart-cpu.html`, and `sys-chart-net.html`, plus `ShimmeringText` waiting loaders in `home-ai.html`.
  - **Three.js (`three.min.js` r147 UMD):** 60Hz delta-time `requestAnimationFrame` (`dpr <= 1.5`, auto-pauses when hidden) wireframe geodesic + orbital particles in `home-clock.html` / `client-clock.html` and wireframe torus-knot sculpture in `media-focus.html`.
  - **GSAP (`gsap.min.js` 3.12.5, 60fps ticker) & Anime.js (`anime.min.js` 3.2.2):** Staggered reveals, notification drop-ins, Clock-to-AOD transitions, GPU `scaleX` progress bars, SVG ring sweeps, equalizers, and dot-matrix loaders.

### Non-Goals
- Recompiling `PhoneBoxAgent` or `PhoneBox.apk`.
- Interactive buttons, sliders, or `shortcuts` (`cfg["shortcuts"] = []`).

---

## 3. Architecture & Screen Design

### Visual & Theme Override (`ui/theme.json` + `nebula_palette.py`)
- `~/.config/PhoneBox/ui/theme.json` sets `"mode": "monochrome"`.
- Both `phonebox-sync-theme` and `phonebox-pc-bridge` honor monochrome mode: `display.accent` stays `#ffffff`, `artTint` stays `false`, any uploaded wallpaper is removed (`DELETE /api/settings/wallpaper`) so the panel stays pure B&W `#000000`/`#FFFFFF`, and `/api/push/nebula` broadcasts monochrome B&W tokens.

### Page 1: `home` (`Home`) — 12×6 Grid
| Widget | Grid `(x,y,w,h)` | Libraries | Purpose |
| :--- | :--- | :--- | :--- |
| `home-clock` | `(0, 0, 5, 4)` | Three.js, GSAP, Anime.js | 60Hz 3D wireframe polyhedron backdrop, tabular clock/date, Clock->AOD morph on `push.fullscreen`, `WS` badge, weather pill, battery SVG, and live shell line. |
| `home-context` | `(5, 0, 7, 4)` | GSAP, Anime.js | Priority feed: D-Bus TTL notification banner (`notif`), active `agentwork` sessions + Hyprland focused window strip, passive `state.media` preview + Anime equalizer, or calm weather/tokens/uptime summary. |
| `home-telemetry` | `(0, 4, 6, 2)` | Bklit React, GSAP, Anime.js | 4-column CPU+°C, RAM/swap, Net `↓/↑`, Ping ms over smooth 60Hz Bklit `LiveLineChart` stream + loading indicator. |
| `home-ai` | `(6, 4, 6, 2)` | Bklit React, GSAP, Anime.js | Active qBit download override; otherwise rotating AGY circular quota rings (`ShimmeringText` loader) & OpenCode Zen key strip. |

### Page 2: `system` (`System`) — 12×6 Grid
| Widget | Grid `(x,y,w,h)` | Type / Libs | Purpose |
| :--- | :--- | :--- | :--- |
| `sys-overview` | `(0, 0, 5, 3)` | `html` + GSAP, Anime.js | CPU model/load/°C, `WS` badge, animated RAM/Swap/`/` Disk bars, Net, Ping, uptime (no iGPU telemetry). |
| `sys-procs` | `(5, 0, 7, 3)` | `html` + GSAP, Anime.js | Monochrome top CPU/RAM processes list fed by `push.topprocs` (`phonebox-pc-bridge`). |
| `sys-chart-cpu` | `(0, 3, 6, 3)` | Bklit React (`LiveLineChart`) | Pure B&W 60Hz smooth-scrolling CPU trace + GPU `scaleX` RAM rail. |
| `sys-chart-net` | `(6, 3, 6, 3)` | Bklit React (`LiveLineChart`) | Pure B&W 60Hz smooth-scrolling Network Down trace + `↑` speed indicator. |

### Page 3: `media` (`Media`) — 12×6 Grid
| Widget | Grid `(x,y,w,h)` | Type / Libs | Purpose |
| :--- | :--- | :--- | :--- |
| `media-focus` | `(0, 0, 8, 6)` | `html` + Three.js, GSAP, Anime.js | 60Hz 3D wireframe torus-knot sculpture, grayscale album art or spinning monochrome vinyl, Anime equalizer, 60Hz `scaleX` playback fill, and standby desk/audio telemetry. |
| `clock` | `(8, 0, 4, 2)` | `clock` (`status: false`, `weather: true`) | Native glanceable clock & weather. |
| `forecast` | `(8, 2, 4, 4)` | `forecast` (`mode: "daily"`) | Native 7-day forecast. |

### Page 4: `clock` (`Clock`) — 12×6 Grid
| Widget | Grid `(x,y,w,h)` | Type / Libs | Purpose |
| :--- | :--- | :--- | :--- |
| `client-clock` | `(0, 0, 12, 6)` | `html` + Three.js, GSAP, Anime.js | Pure client-side WebView timepiece (`new Date()`, local `getBattery()`, offline status pill) activated automatically on `>10s` PC disconnect before `standby: "data"` screen-off; auto-returns to `home` when PC reconnects. |

---

## 4. Verification Strategy

1. `python3 -m unittest discover -s /home/zenith/.config/PhoneBox/ui/tests -v` covering `nebula_palette.py`, `phonebox-pc-bridge` monochrome/Hyprland/notif helpers, `phonebox-dock` fullscreen BabyTouchLock enforcement, `build_config.py` grid & rules invariants, `node --check`, zero `backdrop-filter` CSS/HTML, zero buttons/inputs, cold-start null payloads, and XSS `esc()` coverage.
2. Live deployment via `build_config.py --apply`, `systemctl --user daemon-reload`, and service restarts.
3. Verify live `/api/settings`, fullscreen BabyTouchLock window frame (`[0,0][2340,1080]` / `fillxfill`), Clock-to-AOD animation, and Client Clock rendering via ADB screenshots on Vivo 1951 (`192.168.1.36:5555`).
