# Nord Kiosk 0.1.6 – experimental
**Before Start:** stop other local display apps, leave Start on boot / Watchdog off, connect HDMI, USB touchscreen and keyboard. Start from the app page, inspect Log from your phone.

Start with defaults. The physical display opens HA. Sign in manually with a dedicated non-admin local user; the session persists inside the app. Do not use an unattended admin account. Nord Dashboard 0.2.0 is currently admin-only, so test the standard HA dashboard first.

After initial display and touch work, try resolution **1920x1080** and refresh_rate **120**. The log reports the actual display mode. Unavailable modes are not guaranteed. If touch is missing, collect the Wayland and event device lines; keep touch_device and keyboard_device at auto.

Chromium runs without disabling its sandbox. The private seatd service needs elevated hardware access; Weston and Chromium run as separate non-root users; do not disable protection mode to fix failures. No REST port or Home Assistant API access is requested. Stop/uninstall the app from your phone if testing fails. Do not enable auto-start until tests pass.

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
