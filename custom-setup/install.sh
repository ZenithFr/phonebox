#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PB_CFG="$HOME/.config/PhoneBox"
PB_UI="$PB_CFG/ui"

mkdir -p "$PB_UI" "$PB_CFG/docs" "$HOME/.local/bin" "$HOME/.config/systemd/user"
mkdir -p "$(dirname "$HOME/.local/share/fonts/craft-fonts/fonts/inter/Inter-Regular.ttf")"

rm -rf "$PB_UI"
cp -a "$ROOT/config/PhoneBox/ui" "$PB_UI"
cp -a "$ROOT/config/PhoneBox/docs/." "$PB_CFG/docs/"
cp -a "$ROOT/bin/." "$HOME/.local/bin/"
chmod +x "$HOME/.local/bin/phonebox-sync-theme" \
  "$HOME/.local/bin/phonebox-pc-bridge" \
  "$HOME/.local/bin/phonebox-dock" \
  "$HOME/.local/bin/phonebox-hypr-fullscreen"
cp -a "$ROOT/systemd/user/." "$HOME/.config/systemd/user/"
cp -a "$ROOT/assets/Inter-Regular.ttf" \
  "$HOME/.local/share/fonts/craft-fonts/fonts/inter/Inter-Regular.ttf"

# Pure B&W: remove any PhoneBox wallpaper (file store + live agent).
rm -f "$PB_CFG"/wallpaper.jpg "$PB_CFG"/wallpaper.png "$PB_CFG"/wallpaper.webp
rm -f "$HOME/.cache/phonebox-wallpaper.sha256"

if curl -fsS --max-time 2 http://127.0.0.1:8765/api/info >/dev/null 2>&1; then
  curl -fsS --max-time 3 -X DELETE http://127.0.0.1:8765/api/settings/wallpaper >/dev/null || true
  python3 "$PB_UI/build_config.py" --apply
fi

if command -v systemctl >/dev/null 2>&1; then
  systemctl --user daemon-reload || true
  systemctl --user enable --now phonebox-dock.service \
    phonebox-hypr-fullscreen.service phonebox-pc-bridge.service || true
fi

echo "Custom PhoneBox setup installed."
