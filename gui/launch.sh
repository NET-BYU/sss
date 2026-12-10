#!/usr/bin/env bash
# Opens SSS Control full screen on the Pi's touchscreen once the sign service is up.
# Used by the login autostart entry and the desktop icon (see install.sh).
URL="http://127.0.0.1:8000"
for _ in $(seq 60); do
    curl -fs -o /dev/null "$URL" && break
    sleep 1
done
# The profile name lets the panel's "Exit to desktop" button find and close this window.
# The wayland IME flags make Raspberry Pi OS's on-screen keyboard appear for the link box.
exec chromium --kiosk --app="$URL" \
    --user-data-dir="$HOME/.config/sss-control-profile" \
    --ozone-platform=wayland --enable-wayland-ime --wayland-text-input-version=3 \
    --noerrdialogs --disable-session-crashed-bubble --no-first-run --password-store=basic \
    --overscroll-history-navigation=0 --disable-pinch --disable-features=Translate
