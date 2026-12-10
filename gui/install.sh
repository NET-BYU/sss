#!/usr/bin/env bash
# Sets up SSS Control on the sign's Raspberry Pi. Run once from the repo root as
# the desktop user:  ./gui/install.sh
#   - sss-gui.service runs the sign and the panel's backend (replaces the kiosk)
#   - the panel opens full screen at login, and a desktop icon reopens it
#   - the panel may reboot / shut down the Pi without a password
set -euo pipefail
cd "$(dirname "$0")/.."
REPO="$PWD"
PYTHON="$REPO/.venv/bin/python"
[ -x "$PYTHON" ] || PYTHON="$REPO/venv/bin/python"
chmod +x gui/launch.sh

sudo tee /etc/systemd/system/sss-gui.service >/dev/null <<EOF
[Unit]
Description=SSS Control: runs the sign and its touchscreen panel
After=network-online.target
Wants=network-online.target
# Only one program can drive the sign
Conflicts=sss-kiosk.service sss-live.service

[Service]
Type=simple
WorkingDirectory=$REPO
Environment=PYTHONUNBUFFERED=1
ExecStart=$PYTHON -m gui.server -n --host 0.0.0.0
Restart=always
RestartSec=3
User=$USER

[Install]
WantedBy=multi-user.target
EOF

RULE=/etc/sudoers.d/sss-control
echo "$USER ALL=(root) NOPASSWD: /usr/bin/systemctl reboot, /usr/bin/systemctl poweroff" | sudo tee $RULE.tmp >/dev/null
sudo visudo -cf $RULE.tmp >/dev/null && sudo mv $RULE.tmp $RULE && sudo chmod 440 $RULE

DESKTOP_ENTRY="[Desktop Entry]
Type=Application
Name=SSS Control
Comment=Touchscreen panel for the Seven Segment Sign
Exec=$REPO/gui/launch.sh
Icon=video-display
Terminal=false"
mkdir -p ~/.config/autostart ~/.local/share/applications ~/Desktop
echo "$DESKTOP_ENTRY" > ~/.config/autostart/sss-control.desktop
echo "$DESKTOP_ENTRY" > ~/.local/share/applications/sss-control.desktop
echo "$DESKTOP_ENTRY" > ~/Desktop/sss-control.desktop
chmod +x ~/Desktop/sss-control.desktop

for old in sss-kiosk sss-live; do
    sudo systemctl disable --now "$old" 2>/dev/null || true
done
sudo systemctl daemon-reload
sudo systemctl enable --now sss-gui
echo "SSS Control is running. It opens full screen at the next login; open it now with: $REPO/gui/launch.sh &"
