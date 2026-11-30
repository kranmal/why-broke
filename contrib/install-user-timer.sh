#!/usr/bin/env bash
# Installs (or with --remove, uninstalls) a per-user systemd timer that takes a
# why-broke snapshot 2 minutes after login and every 30 minutes after that.
# No root needed. Don't move this folder afterwards: the timer points at it.
set -euo pipefail

repo="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
dir="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"

if [ "${1:-}" = "--remove" ]; then
  systemctl --user disable --now why-broke.timer 2>/dev/null || true
  rm -f "$dir/why-broke.service" "$dir/why-broke.timer"
  systemctl --user daemon-reload
  echo "Timer removed. Your saved history was kept."
  exit 0
fi

command -v systemctl >/dev/null || { echo "systemd not found; run 'python3 -m why_broke snapshot' manually instead."; exit 1; }
python="$(command -v python3)"

mkdir -p "$dir"
cat > "$dir/why-broke.service" <<UNIT
[Unit]
Description=why-broke state snapshot

[Service]
Type=oneshot
WorkingDirectory=$repo
ExecStart=$python -m why_broke snapshot
UNIT
cp "$repo/contrib/why-broke.timer" "$dir/why-broke.timer"

systemctl --user daemon-reload
systemctl --user enable --now why-broke.timer
systemctl --user start why-broke.service
echo
echo "Done. why-broke will now keep watching automatically."
systemctl --user list-timers why-broke.timer --no-pager
