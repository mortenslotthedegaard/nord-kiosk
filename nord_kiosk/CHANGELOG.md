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
