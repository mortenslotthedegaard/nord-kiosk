"""Nord Kiosk prototype. No Home Assistant API token or stored login password."""
import glob
import grp
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
import os
import pathlib
import pwd
import re
import signal
import stat
import subprocess
import threading
import time
from urllib.parse import urlsplit
from urllib.request import urlopen
from urllib.error import HTTPError

LOG = logging.getLogger("nord-kiosk")
STOP = threading.Event()
WAYLAND_SOCKET = "wayland-nord"
RUN = pathlib.Path("/run/nord-kiosk")
PROFILE = pathlib.Path("/data/chromium")
TEST_URL = "file:///opt/nord-kiosk/test-screen.html"
GOOGLE_ID = "mclkkofklkfljcocdinagocijmpgbhab"
GOOGLE_PROFILE = pathlib.Path("/data/google-keyboard-test")
GOOGLE_TEST_URL = "http://127.0.0.1:8765/"
GOOGLE_POLICY = pathlib.Path("/etc/chromium/policies/managed/keyboard-test.json")
EVENT = re.compile(r"event(?:[0-9]|1[0-9]|2[0-5])$")
OUTPUT = re.compile(r"[A-Za-z0-9_.-]+$")
RESOLUTION = re.compile(r"[1-9][0-9]{2,4}x[1-9][0-9]{2,4}$")
DEFAULTS = {
    "dashboard_url": "http://homeassistant",
    "display_output": "auto", "resolution": "auto", "refresh_rate": 0,
    "gpu_device": "auto", "touch_device": "auto", "keyboard_device": "auto",
    "software_rendering": False, "screen_timeout": 0, "test_screen": False, "touch_reconnect": False, "desktop_mode": False, "google_keyboard": "off", "nord_keyboard": False,
}


def validate(raw):
    cfg = DEFAULTS | raw
    url = urlsplit(cfg["dashboard_url"])
    if url.scheme not in ("http", "https") or not url.hostname or url.username or url.password:
        raise ValueError("dashboard_url must be an HTTP(S) URL without credentials")
    if url.query or url.fragment:
        raise ValueError("Use a plain dashboard path, without query or fragment")
    for key in ("touch_device", "keyboard_device"):
        if cfg[key] != "auto" and not EVENT.fullmatch(cfg[key]):
            raise ValueError(f"{key} must be auto or event0 through event25")
    if cfg["gpu_device"] not in ("auto", "card0", "card1"):
        raise ValueError("Invalid GPU")
    if not OUTPUT.fullmatch(cfg["display_output"]):
        raise ValueError("Invalid display output")
    if cfg["resolution"] != "auto" and not RESOLUTION.fullmatch(cfg["resolution"]):
        raise ValueError("Invalid resolution (example: 1920x1080)")
    rate = float(cfg["refresh_rate"])
    if not 0 <= rate <= 240 or (rate and cfg["resolution"] == "auto"):
        raise ValueError("Set explicit resolution when requesting refresh_rate (0-240)")
    cfg["refresh_rate"] = rate
    timeout = int(cfg["screen_timeout"])
    if not 0 <= timeout <= 86400:
        raise ValueError("Invalid screen_timeout")
    cfg["screen_timeout"] = timeout
    if not isinstance(cfg["software_rendering"], bool):
        raise ValueError("software_rendering must be boolean")
    for flag in ("test_screen", "touch_reconnect", "desktop_mode", "nord_keyboard"):
        if not isinstance(cfg[flag], bool):
            raise ValueError(f"{flag} must be boolean")
    if cfg["nord_keyboard"] and not cfg["desktop_mode"]:
        raise ValueError("Enable desktop_mode before using Nord keyboard")
    if cfg["google_keyboard"] not in ("off", "setup", "kiosk"):
        raise ValueError("Invalid Google keyboard test mode")
    if cfg["google_keyboard"] != "off" and not cfg["desktop_mode"]:
        raise ValueError("Enable desktop_mode before testing Google keyboard")
    return cfg


def command(args, env=None, check=True, timeout=15):
    return subprocess.run(args, env=env, check=check, timeout=timeout,
                          text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)


def alive(proc):
    return proc is not None and proc.poll() is None


def spawn(args, env=None):
    return subprocess.Popen(args, env=env, start_new_session=True, stdin=subprocess.DEVNULL)


def stop_process(proc):
    if proc is None:
        return
    try:
        os.killpg(proc.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        proc.wait(timeout=3)


def select_display(cfg):
    cards = []
    connectors = []
    for path in sorted(pathlib.Path("/sys/class/drm").glob("card*-*/status")):
        card, connector = path.parent.name.split("-", 1)
        if os.path.exists("/dev/dri/" + card) and path.read_text().strip() == "connected":
            connectors.append((card, connector))
            if card not in cards:
                cards.append(card)
    gpu = cfg["gpu_device"]
    if gpu == "auto":
        gpu = next((card for card, output in connectors
                    if cfg["display_output"] == "auto" or output == cfg["display_output"]),
                   next((card for card in ("card0", "card1") if os.path.exists("/dev/dri/" + card)), None))
    if not gpu or not os.path.exists("/dev/dri/" + gpu):
        raise RuntimeError("No accessible DRM card")
    outputs = [output for card, output in connectors if card == gpu]
    target = (outputs[0] if outputs else None) if cfg["display_output"] == "auto" else cfg["display_output"]
    LOG.info("DRM device: %s; connected outputs: %s; selected: %s", gpu, outputs, target)
    if cfg["display_output"] != "auto" and target not in outputs:
        raise RuntimeError("Requested DRM connector is not connected")
    return gpu, target


def shell_name(cfg):
    return "desktop-shell.so" if cfg["desktop_mode"] else "kiosk-shell.so"


def weston_config(cfg, target):
    lines = ["[core]", f"shell={shell_name(cfg)}", "require-input=false",
             f"idle-time={cfg['screen_timeout']}", "", "[keyboard]", "keymap_layout=dk"]
    if cfg["desktop_mode"]:
        lines += ["", "[shell]", "panel-position=none", "locking=false",
                  "background-color=0xff000000", "", "[input-method]",
                  "path=" + ("/usr/local/libexec/nord-keyboard" if cfg["nord_keyboard"] else "/usr/libexec/weston-keyboard")]
    if target and cfg["resolution"] != "auto":
        mode = cfg["resolution"]
        if cfg["refresh_rate"]:
            mode += f"@{cfg['refresh_rate']:g}"
        lines += ["", "[output]", f"name={target}", f"mode={mode}"]
    return "\n".join(lines) + "\n"


def diagnostics():
    for path in sorted(glob.glob("/dev/input/event*")):
        namefile = pathlib.Path("/sys/class/input") / pathlib.Path(path).name / "device/name"
        try:
            name = namefile.read_text().strip()
        except OSError:
            name = "unknown"
        LOG.info("Input: %s (%s)", path, name)
    LOG.info("Host udev database present: %s", pathlib.Path("/run/udev/data").is_dir())


def touch_snapshot(sys_input=pathlib.Path("/sys/class/input"), udev=pathlib.Path("/run/udev/data")):
    """Track only touchscreens advertised by the host udev database (read-only)."""
    result = set()
    for path in sys_input.glob("event*"):
        try:
            dev = (path / "dev").read_text().strip()
            if not re.fullmatch(r"13:[0-9]+", dev):
                continue
            props = (udev / ("c" + dev)).read_text().splitlines()
            if "E:ID_INPUT_TOUCHSCREEN=1" in props:
                result.add((path.name, dev, str(path.resolve())))
        except OSError:
            continue
    return frozenset(result)


class TouchReconnect:
    """Debounce a changed, nonempty touchscreen set; no raw input is captured."""
    def __init__(self, initial):
        self.initial = initial
        self.previous = initial
        self.candidate = None
        self.streak = 0

    def observe(self, current):
        if current != self.previous:
            added = current - self.previous
            removed = self.previous - current
            LOG.info("Touch device change: %d added, %d removed", len(added), len(removed))
            self.previous = current
            # React to addition, not removal. A change during debounce cancels
            # the previous candidate unless another touchscreen was added.
            self.candidate = current if added else None
            self.streak = 1 if added else 0
            return False
        if self.candidate is None or not current:
            return False
        self.streak += 1
        return self.streak >= 3


def google_policy():
    # Keep every other extension blocked, and limit this extension's test access
    # to the loopback page, not the Home Assistant origin.
    return {
        "ExtensionSettings": {
            "*": {"installation_mode": "blocked"},
            GOOGLE_ID: {
                "installation_mode": "force_installed",
                "update_url": "https://clients2.google.com/service/update2/crx",
                "toolbar_pin": "force_pinned",
                "runtime_blocked_hosts": ["*://*"],
                "runtime_allowed_hosts": ["http://127.0.0.1"],
            },
        },
        "URLBlocklist": ["*"],
        "URLAllowlist": [GOOGLE_TEST_URL, "chrome://extensions", "chrome://policy",
                         "chrome-extension://" + GOOGLE_ID],
    }


class KeyboardTestHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/":
            self.send_error(404)
            return
        page = pathlib.Path("/opt/nord-kiosk/test-screen.html").read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(page)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(page)

    def log_message(self, *_):
        pass


def browser_args(cfg):
    google = cfg["google_keyboard"] != "off"
    profile = GOOGLE_PROFILE if google else PROFILE
    account = "keyboardtest" if google else "kiosk"
    window = "--start-maximized" if cfg["google_keyboard"] == "setup" else "--kiosk"
    args = ["gosu", account, "dbus-run-session", "--", "chromium", window, "--ozone-platform=wayland",
            "--no-first-run", "--no-default-browser-check", "--disable-dev-shm-usage",
            "--noerrdialogs", f"--user-data-dir={profile}"]
    if cfg["software_rendering"]:
        args.append("--disable-gpu")
    if google:
        args.append("--disable-wayland-ime")
        return [*args, GOOGLE_TEST_URL]
    if cfg["desktop_mode"]:
        args.extend(["--enable-wayland-ime", "--wayland-text-input-version=1"])
        LOG.info("Desktop mode: requesting Chromium Wayland input method protocol v1")
    return [*args, TEST_URL if cfg["test_screen"] else cfg["dashboard_url"]]


def wait_for_ha(cfg):
    if cfg["test_screen"] or cfg["google_keyboard"] != "off":
        LOG.info("Local test screen enabled; skipping HA network probe")
        return not STOP.is_set()
    url = cfg["dashboard_url"]
    for attempt in range(3):
        if STOP.is_set():
            return False
        try:
            with urlopen(url, timeout=3) as response:
                LOG.info("HA reachable: HTTP %s", response.status)
                return True
        except HTTPError as exc:
            LOG.info("HA reachable: HTTP %s", exc.code)
            return True
        except (OSError, ValueError) as exc:
            reason = getattr(exc, "reason", exc)
            LOG.warning("HA probe %d/3 failed: %s", attempt + 1, type(reason).__name__)
            if attempt < 2:
                STOP.wait(2)
    LOG.warning("HA did not answer yet; browser will still launch")
    return not STOP.is_set()


def private_dir(path, user, mode=0o700, group=None):
    account = pwd.getpwnam(user)
    path.mkdir(mode=mode, parents=True, exist_ok=True)
    os.chown(path, account.pw_uid, account.pw_gid if group is None else group)
    path.chmod(mode)


def prepare(cfg):
    RUN.mkdir(mode=0o755, parents=True, exist_ok=True)
    private_dir(PROFILE, "kiosk")
    if cfg["google_keyboard"] != "off":
        private_dir(GOOGLE_PROFILE, "keyboardtest")
        GOOGLE_POLICY.write_text(json.dumps(google_policy()))
        GOOGLE_POLICY.chmod(0o644)
    else:
        GOOGLE_POLICY.unlink(missing_ok=True)
    # Render node is the only hardware group shared with the browser.
    for node in glob.glob("/dev/dri/renderD*"):
        info = os.stat(node)
        if stat.S_ISCHR(info.st_mode) and info.st_gid not in (0, grp.getgrnam("compositor").gr_gid):
            gid = str(info.st_gid)
            if command(["getent", "group", gid], check=False).returncode:
                command(["groupadd", "-g", gid, f"renderhost{gid}"])
            for account in ("kiosk", "compositor", "keyboardtest"):
                command(["usermod", "-aG", gid, account])
    private_dir(RUN / "browser", "keyboardtest" if cfg["google_keyboard"] != "off" else "kiosk")
    private_dir(RUN / "display", "compositor")


def wait_socket(path, process, label):
    for _ in range(30):
        if STOP.is_set():
            return False
        if not alive(process):
            raise RuntimeError(f"{label} exited before its socket was ready")
        if path.is_socket():
            return True
        STOP.wait(1)
    raise RuntimeError(f"{label} socket did not become ready")


def run(cfg):
    if cfg["touch_device"] != "auto" or cfg["keyboard_device"] != "auto":
        raise ValueError("Wayland requires automatic input discovery; reset input settings to auto")
    seatd = compositor = browser = None
    env = os.environ.copy()
    for key in ("SUPERVISOR_TOKEN", "HASSIO_TOKEN", "DISPLAY", "XAUTHORITY", "WAYLAND_DISPLAY", "SEATD_SOCK", "DBUS_SESSION_BUS_ADDRESS", "DBUS_SYSTEM_BUS_ADDRESS", "FONTCONFIG_FILE", "FONTCONFIG_PATH", "FONTCONFIG_SYSROOT"):
        env.pop(key, None)
    prepare(cfg)
    diagnostics()
    touch_monitor = TouchReconnect(touch_snapshot())
    LOG.info("Touch recovery %s; initial touchscreen count: %d", cfg["touch_reconnect"], len(touch_monitor.initial))
    gpu, output = select_display(cfg)
    config_path = RUN / "weston.ini"
    config_path.write_text(weston_config(cfg, output))
    config_path.chmod(0o644)
    seat_path = pathlib.Path("/run/seatd.sock")
    display_dir = RUN / "display"
    wayland_path = display_dir / WAYLAND_SOCKET
    test_server = None
    try:
        if cfg["google_keyboard"] != "off":
            test_server = ThreadingHTTPServer(("127.0.0.1", 8765), KeyboardTestHandler)
            threading.Thread(target=test_server.serve_forever, daemon=True).start()
            LOG.info("Google keyboard TEST enabled (%s); HA profile not used", cfg["google_keyboard"])
        # Private seatd instance, with no Linux virtual-console binding.
        seat_env = env | {"SEATD_VTBOUND": "0"}
        seatd = spawn(["seatd", "-g", "compositor", "-l", "info"], seat_env)
        if not wait_socket(seat_path, seatd, "seatd"):
            return
        compositor_env = env | {"HOME": "/home/compositor", "XDG_RUNTIME_DIR": str(display_dir),
                                "SEATD_SOCK": str(seat_path), "LIBSEAT_BACKEND": "seatd"}
        args = ["gosu", "compositor", "weston", "--backend=drm", f"--shell={shell_name(cfg)}",
                f"--config={config_path}", f"--socket={WAYLAND_SOCKET}", f"--drm-device={gpu}",
                "--continue-without-input"]
        if cfg["software_rendering"]:
            args.append("--renderer=pixman")
        LOG.info("Starting Weston DRM, shell=%s idle=%ds, without virtual terminal", shell_name(cfg), cfg["screen_timeout"])
        compositor = spawn(args, compositor_env)
        if not wait_socket(wayland_path, compositor, "Weston"):
            return
        # Permit the browser to connect to Wayland, but never to the seatd socket.
        shared = grp.getgrnam("waylandshare").gr_gid
        os.chown(wayland_path, -1, shared)
        wayland_path.chmod(0o660)
        os.chown(display_dir, -1, shared)
        display_dir.chmod(0o710)
        browser_user = "keyboardtest" if cfg["google_keyboard"] != "off" else "kiosk"
        browser_env = env | {"HOME": f"/home/{browser_user}", "XDG_RUNTIME_DIR": str(RUN / "browser"),
                             "WAYLAND_DISPLAY": str(wayland_path),
                             "FONTCONFIG_FILE": "/etc/fonts/fonts.conf",
                             "FONTCONFIG_PATH": "/etc/fonts"}
        font = command(["gosu", browser_user, "fc-match", "sans-serif"], browser_env)
        LOG.info("Browser font check: %s", font.stdout.strip())
        try:
            result = command(["gosu", browser_user, "wayland-info"], browser_env, check=False)
            LOG.info("Wayland output/input report:\n%s", result.stdout.strip())
        except (OSError, subprocess.SubprocessError):
            LOG.warning("Wayland diagnostics not available")
        if not wait_for_ha(cfg):
            return
        failures = 0
        while not STOP.is_set() and alive(compositor) and alive(seatd):
            started = time.monotonic()
            LOG.info("Launching unprivileged Chromium with sandbox enabled")
            browser = spawn(browser_args(cfg), browser_env)
            while alive(browser) and alive(compositor) and alive(seatd) and not STOP.wait(2):
                if cfg["touch_reconnect"] and touch_monitor.observe(touch_snapshot()):
                    raise RuntimeError("Touchscreen reconnected; restart requested (requires HA app Watchdog enabled)")
            stop_process(browser)
            browser = None
            if STOP.is_set():
                break
            if not alive(compositor) or not alive(seatd):
                raise RuntimeError("Wayland compositor/seat manager exited")
            failures = failures + 1 if time.monotonic() - started < 60 else 0
            if failures >= 3:
                raise RuntimeError("Chromium repeatedly failed. Check sandbox and graphics logs; no insecure fallback.")
            STOP.wait(min(30, 2 ** (failures + 1)))
        if not STOP.is_set():
            raise RuntimeError("Wayland compositor/seat manager exited")
    finally:
        for proc in (browser, compositor, seatd):
            stop_process(proc)
        if test_server is not None:
            test_server.shutdown()
            test_server.server_close()


def main():
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: STOP.set())
    try:
        cfg = validate(json.loads(pathlib.Path("/data/options.json").read_text()))
        run(cfg)
    except (ValueError, KeyError, OSError, RuntimeError, subprocess.SubprocessError) as exc:
        LOG.error("Nord Kiosk stopped: %s", exc)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
