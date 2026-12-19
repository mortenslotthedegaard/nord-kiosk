# 0.1.6 (experimental)
- Optional original Nord keyboard styling and Danish letter layout, separate numeric layout, built from Weston 14.0.2 open-source keyboard.
- Retain native IME and existing unmodified keyboard as fallback. No browser extension needed.
- UTF-8 preedit backspace guard and no surrounding text logging.

# 0.1.5 (experimental)
- Optional isolated Google Input Tools keyboard trial. Force-install only official extension, block other browsing, use separate Linux account and profile, loopback-only test page.
- Default off; stable kiosk and native keyboard unchanged.

# 0.1.4 (experimental)
- Request text-input protocol v1 explicitly for experimental desktop-mode Chromium, matching Weston 14 advertised globals.
- Add offline plain text and numeric input fields to isolate virtual keyboard activation from HA.
- No additional privileges or changes to stable kiosk mode.

# 0.1.3 (experimental)
- Default to HTTP port 80 for newer HAOS; preserve explicitly configured URL.
- Optional debounced touchscreen reconnect recovery via Supervisor Watchdog, no added privileges.
- Optional desktop-shell mode to test native virtual keyboard and standby; Danish physical keymap.
- Ensure fontconfig configuration and private browser D-Bus session; keep sandbox enabled.
- Shorten HA readiness probe and log failure type.
- Add offline local test screen to isolate rendering and touch from HA networking.

# 0.1.2 (experimental)
- Use Debian Trixie seatd default socket path; keep socket restricted to compositor group.

# 0.1.1 (experimental)
- Replace Xorg with Weston DRM and private VT-unbound seatd to address HAOS console access denial.
- Separate compositor and browser users, retain Chromium sandbox. Remove virtual-console mappings.
- Automatic Wayland input detection and Wayland mode reporting; hardware validation pending.

# 0.1.0 (experimental)
- Local Xorg/Chromium display, unprivileged browser with sandbox enabled.
- Read-only host udev database, explicit input/DRM/console device mappings.
- Persistent manually authenticated browser profile.
- Display mode and refresh rate settings; XInput / XRandR diagnostics.
- Bounded browser restart, stop handling and reconnect detection.
- Initial x86-64 hardware prototype; no claim of validated touch, GPU acceleration or 120 Hz.
