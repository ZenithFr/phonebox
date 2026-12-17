# Custom PhoneBox Setup — Monochrome Noir HUD

Our custom setup layered on top of [ersinkoc/phonebox](https://github.com/ersinkoc/phonebox).
This is **not** the stock UI/config: it replaces the dashboard pages with a passive,
pure black-and-white (`#000000` / `#FFFFFF`) HUD and removes the background wallpaper.

## What is included

- `config/PhoneBox/ui/` — modular widget sources, shared CSS/JS, `build_config.py`,
  `nebula_palette.py`, `theme.json` (`"mode": "monochrome"`), vendored JS libs
  (GSAP, Anime.js, Three.js, Bklit), Bklit build entry, and unit tests.
- `config/PhoneBox/docs/` — UI overhaul design and implementation notes.
- `bin/` — custom `phonebox-pc-bridge`, `phonebox-sync-theme`, `phonebox-dock`,
  and `phonebox-hypr-fullscreen` scripts.
- `systemd/user/` — user services for the agent, dock, Hyprland fullscreen bridge,
  and PC bridge.
- `assets/Inter-Regular.ttf` — custom UI font (`PB Custom`).

## Pages (12×6 passive grid, zero shortcuts/buttons)

1. `home` — `home-clock`, `home-context`, `home-telemetry`, `home-ai`
2. `system` — `sys-overview`, `sys-procs`, `sys-chart-cpu`, `sys-chart-net`
3. `media` — single full-width `media-focus` (flat artwork, metadata and PC audio/token/uptime stats)
4. `clock` — standalone client-side `client-clock`

## Walls / background

Pure B&W only: no wallpaper is shipped or uploaded. In monochrome mode
`phonebox-sync-theme` calls `DELETE /api/settings/wallpaper`, and `install.sh`
removes/clears any existing `wallpaper.{jpg,png,webp}` from PhoneBox.

## Install (assumes home `/home/zenith`, matching the bundled services/scripts)

```bash
./custom-setup/install.sh
```

Manual equivalent:

1. Copy `config/PhoneBox/ui` → `~/.config/PhoneBox/ui` and `config/PhoneBox/docs` → `~/.config/PhoneBox/docs`.
2. Copy `bin/*` → `~/.local/bin/` and `chmod +x` them.
3. Copy `systemd/user/*.service` → `~/.config/systemd/user/` and run `systemctl --user daemon-reload`.
4. Copy `assets/Inter-Regular.ttf` → `~/.local/share/fonts/craft-fonts/fonts/inter/Inter-Regular.ttf`.
5. Clear wallpaper: `rm -f ~/.config/PhoneBox/wallpaper.{jpg,png,webp}` and
   `curl -X DELETE http://127.0.0.1:8765/api/settings/wallpaper`.
6. Apply the UI config: `python3 ~/.config/PhoneBox/ui/build_config.py --apply`.

Secrets and machine-specific `config.json` (LAN tokens, keys, weather, phone
serials, etc.) are intentionally **not** committed. `build_config.py --apply`
merges the custom UI onto the existing live settings while preserving non-UI keys.

## Verify

```bash
python3 -m unittest discover -s ~/.config/PhoneBox/ui/tests -v
```
