# Nord Kiosk – 0.1.1 (experimental)

Separate Home Assistant OS app for a local display, focused on Intel x86-64 mini PCs with HDMI and USB HID touch. Uses Debian Chromium and Weston/Wayland; does not alter HAOS, Nord Dashboard or its GitHub repository.

**Status:** hardware prototype. Not yet verified on the target machine. Do not enable start-on-boot or Supervisor watchdog before the first successful tests. Only run one display app at a time.

## Installation

1. Make a fresh HA backup and download it and its emergency kit outside the mini PC.
2. Stop HAOSKiosk (puterboy) and any other local display add-on. Turn off their start-on-boot/watchdog while testing.
3. In Home Assistant, go to Settings → Apps (Add-ons) → App Store → ⋮ → Repositories.
4. Add `https://github.com/mortenslotthedegaard/nord-kiosk`. Turn on advanced mode in your user profile if the experimental app is hidden.
5. Install **Nord Kiosk**. The first install builds its image locally; it can take a while. Check the build log if it fails.
6. Connect screen, USB touch and keyboard directly to the mini PC before starting. Start manually. Initially leave all options at their defaults; open the app Log tab on your phone.
7. Sign in on the physical display using a dedicated local non-admin HA account. Select "keep me logged in" if available. The Chromium profile persists; no passwords are entered in app options.
8. Test the normal HA dashboard, touch, then display mode and restart. Set the exact dashboard URL if needed, not a transient /api/hassio_ingress token URL.

Nord Dashboard 0.2.0 currently declares `panel_admin: true`. A regular HA account will not see that panel until its authorization is deliberately changed and reviewed. Test the standard dashboard first. Do not work around this by using an admin account on an unattended kitchen screen.

## Configuration
| Option | Default | Description |
|---|---|---|
| dashboard_url | http://homeassistant:8123 | HA base URL or direct panel path; no credentials, query, token or fragment |
| display_output | auto | First connected DRM connector or selected output name from log |
| resolution | auto | Preferred EDID mode; choose 1920x1080 to set a refresh rate |
| refresh_rate | 0 | 0 = automatic; request 120 only after basic display works |
| gpu_device | auto | Select connected DRM card, or card0/card1 |
| touch_device | auto | Must remain auto (Wayland automatic udev/libinput) |
| keyboard_device | auto | Must remain auto (Wayland automatic udev/libinput) |
| software_rendering | false | Diagnostic fallback without GPU rendering |
| screen_timeout | 0 | Keep screen awake, or blank via DPMS after a number of seconds |

This version uses Wayland automatic input discovery. Keep both input settings at auto. Use the Input and Wayland report in the log to diagnose missing devices. Replugging devices may require restarting the app.

## Security and scope

A private seatd service runs as root with SYS_ADMIN and mapped graphics/input devices; udev database is read-only. No virtual console is mapped. Weston runs as a dedicated non-root compositor user; Chromium uses a different non-root account and has access to the Wayland socket, not the seatd socket. Elevated hardware access remains and is not equivalent to a fully isolated app. Chromium sandbox remains enabled. If the sandbox fails, the app fails rather than falling back to --no-sandbox. Protection mode and AppArmor remain enabled; no host PID/network, host D-Bus, raw USB, host filesystem or HA API access is requested. No network service/REST port is opened.

The local Chromium profile retains session tokens, so protect backups and physical access. Kiosk mode is not a security boundary. Do not use a privileged HA account or rely on kiosk mode to restrict access to alarms, doors or cameras. The host can still be administered on another device.

## First test & recovery
Record the HAOS version, kernel, mini PC / GPU and display model. On the app Log tab verify:
- Weston starts and the screen shows HA login or dashboard.
- Wayland input report lists the touchscreen (user's existing USB device was Weida Hi-Tech CoolTouchR).
- Tap and drag work, then log in with the kiosk user.
- Set explicit 1920x1080 / 120 and check the active Wayland mode in logs (if unsupported, reset resolution and refresh rate to auto/0).
- Stop and start app; verify the profile stays signed in. Turn display off/on and test.
- Check browser CPU/RAM/GPU before enabling start on boot. Automatic browser restart is bounded to avoid crash loops; no insecure sandbox fallback.
- Confirm Home Assistant stays accessible from another device throughout.

If blank screen/crash: stop Nord Kiosk using phone, keep start-on-boot/watchdog off, collect Log without credentials. If the console does not return, restart the host from HA. The installation does not edit kernel/boot configuration. Restarting the host momentarily interrupts automations. To remove the app, stop and uninstall it; revoke the kiosk user's refresh tokens if retiring it.

## Development
Python standard-library orchestration, package-managed Chromium and Weston, automated unit tests and Docker image build workflow. Source is a new implementation; existing HAOS Kiosk projects are references, not copied source. Hardware integration remains untested. No automatic release/deployment yet. Each release bumps the app version; test upgrades on physical hardware before enabling auto-update.
