# Nord Kiosk 0.1.2 – experimental
**Before Start:** stop other local display apps, leave Start on boot / Watchdog off, connect HDMI, USB touchscreen and keyboard. Start from the app page, inspect Log from your phone.

Start with defaults. The physical display opens HA. Sign in manually with a dedicated non-admin local user; the session persists inside the app. Do not use an unattended admin account. Nord Dashboard 0.2.0 is currently admin-only, so test the standard HA dashboard first.

After initial display and touch work, try resolution **1920x1080** and refresh_rate **120**. The log reports the actual display mode. Unavailable modes are not guaranteed. If touch is missing, collect the Wayland and event device lines; keep touch_device and keyboard_device at auto.

Chromium runs without disabling its sandbox. The private seatd service needs elevated hardware access; Weston and Chromium run as separate non-root users; do not disable protection mode to fix failures. No REST port or Home Assistant API access is requested. Stop/uninstall the app from your phone if testing fails. Do not enable auto-start until tests pass.
