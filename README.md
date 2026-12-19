# Nord Kiosk – 0.1.6 (experimental)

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
| dashboard_url | http://homeassistant | HA base URL or direct panel path; no credentials, query, token or fragment |
| display_output | auto | First connected DRM connector or selected output name from log |
| resolution | auto | Preferred EDID mode; choose 1920x1080 to set a refresh rate |
| refresh_rate | 0 | 0 = automatic; request 120 only after basic display works |
| gpu_device | auto | Select connected DRM card, or card0/card1 |
| touch_device | auto | Must remain auto (Wayland automatic udev/libinput) |
| keyboard_device | auto | Must remain auto (Wayland automatic udev/libinput) |
| test_screen | false | Show offline local rendering and touch test instead of the HA URL |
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

For a black screen, enable **test_screen** and restart; this opens a local blue test page with a touch button, without contacting HA. If needed, also enable **software_rendering** to isolate GPU rendering. Once the test works, turn test_screen off and set dashboard_url to the same working LAN IP URL used on your phone. Restore software_rendering to false once GPU rendering is verified.


### Experimental recovery and display options (0.1.3)
- Keep the existing working LAN URL and 120 Hz configuration. Fresh HAOS installations default to HTTP port 80; older installs can use :8123 explicitly.
- First verify ordinary kiosk mode after update. Enable HA app Watchdog before enabling **touch_reconnect**; it detects a changed/reconnected touchscreen using read-only sysfs/udev information, waits for three stable polls and requests a restart of this app by exiting with an error. It does not restart HAOS or grant hardware permissions. If Watchdog is disabled/disarmed, start the app manually. Disable touch_reconnect if restarting loops occur. Hardware test required.
- **desktop_mode** enables the experimental Weston desktop shell, with hidden panel, unlocked idle mode, native Weston input method and Chromium Wayland IME. It remains optional, with original kiosk shell as default. Test screen_timeout=60, wait, then touch. Try tapping a text field. The physical keyboard layout is Danish; the native on-screen keyboard layout is not guaranteed Danish. Do not select any login credentials until the test display is verified. Reset desktop_mode=false and screen_timeout=0 if it fails.
- These are experimental options; neither true standby/wake nor on-screen keyboard behavior has been validated on the physical machine. No change to privileges.

In 0.1.4, desktop_mode now explicitly requests Wayland text-input v1. Turn test_screen on with desktop_mode to test plain local text and numeric fields without using real credentials. The native keyboard remains experimental; do not assume Danish layout. Turn test_screen back off after testing.


### Google Input Tools trial
Set desktop_mode=true and google_keyboard=setup. A separate Linux user and Chromium profile show a loopback-only local test page with the standard browser toolbar. Google Input Tools is requested from the official Chrome Web Store by policy; all other extensions and normal website navigation remain blocked. Wait for installation, select Danish in the extension options, then enable Danish using its toolbar icon. Do not enter personal data, passwords or HA credentials. Set google_keyboard=kiosk to test the same profile in fullscreen. Set google_keyboard=off and test_screen=false to return to the original HA dashboard and browser profile; the Google trial policy is removed. No extension access to HA is enabled by this feature. Google extension functionality and policy behavior still need physical testing.


### Danish Nord keyboard (experimental)
Set google_keyboard=off, desktop_mode=true, nord_keyboard=true, test_screen=true. The custom input panel is a separate MIT-licensed build of Weston 14.0.2's keyboard client with original dark styling, Danish QWERTY letters and a separate number pad; it retains Weston's Wayland input method protocol. Target: 1920x1080; the fixed logical size may be too wide on smaller screens. Test lower/uppercase, æøå, numbers, symbols, deletion, Enter and focus changes using test data only. It retains upstream text composition semantics. Return to the unmodified keyboard by turning nord_keyboard off; turn test_screen off when ordinary typing is verified. No web extension and no change to GPU, device permissions or HAOS.
