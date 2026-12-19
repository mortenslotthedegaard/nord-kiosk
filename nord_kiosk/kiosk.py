"""Nord Kiosk prototype. No Home Assistant API token or stored login password."""
import glob
import json
import logging
import os
import pathlib
import pwd
import re
import secrets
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
DISPLAY = ":1"
RUN = pathlib.Path("/run/nord-kiosk")
PROFILE = pathlib.Path("/data/chromium")
EVENT = re.compile(r"event(?:[0-9]|1[0-9]|2[0-5])$")
OUTPUT = re.compile(r"[A-Za-z0-9_.-]+$")
RESOLUTION = re.compile(r"[1-9][0-9]{2,4}x[1-9][0-9]{2,4}$")
DEFAULTS = {
    "dashboard_url": "http://homeassistant:8123",
    "display_output": "auto", "resolution": "auto", "refresh_rate": 0,
    "gpu_device": "auto", "touch_device": "auto", "keyboard_device": "auto",
    "software_rendering": False, "screen_timeout": 0,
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


def xorg_config(cfg):
    gpu = cfg["gpu_device"]
    if gpu == "auto":
        connected = sorted(pathlib.Path("/sys/class/drm").glob("card*-*/status"))
        gpu = next((p.parent.name.split("-")[0] for p in connected
                    if p.read_text().strip() == "connected"
                    and os.path.exists("/dev/dri/" + p.parent.name.split("-")[0])), "card0")
        if not os.path.exists("/dev/dri/" + gpu):
            gpu = "card1"
    if not os.path.exists("/dev/dri/" + gpu):
        raise RuntimeError("No accessible DRM card; inspect HAOS device mappings")
    LOG.info("DRM device: %s", gpu)
    config = f'''Section "Device"
    Identifier "NordGPU"
    Driver "modesetting"
    Option "kmsdev" "/dev/dri/{gpu}"
    Option "AccelMethod" "{'none' if cfg['software_rendering'] else 'glamor'}"
EndSection
Section "Screen"
    Identifier "NordScreen"
    Device "NordGPU"
EndSection
'''
    # Optional static fallback if Xorg/udev fails to discover the touchscreen.
    manual = [("Touch", cfg["touch_device"]), ("Keyboard", cfg["keyboard_device"])]
    manual = [(kind, event) for kind, event in manual if event != "auto"]
    if manual:
        config += 'Section "ServerFlags"\n    Option "AutoAddDevices" "false"\nEndSection\n'
        config += 'Section "ServerLayout"\n    Identifier "NordLayout"\n    Screen "NordScreen"\n'
        for kind, event in manual:
            if not os.path.exists("/dev/input/" + event):
                raise RuntimeError(f"Configured {kind} device {event} not present")
            config += f'    InputDevice "Nord{kind}" "SendCoreEvents"\n'
        config += 'EndSection\n'
        for kind, event in manual:
            config += f'''Section "InputDevice"
    Identifier "Nord{kind}"
    Driver "libinput"
    Option "Device" "/dev/input/{event}"
EndSection
'''
    return config


def diagnostics():
    for path in sorted(glob.glob("/dev/input/event*")):
        namefile = pathlib.Path("/sys/class/input") / pathlib.Path(path).name / "device/name"
        try:
            name = namefile.read_text().strip()
        except OSError:
            name = "unknown"
        LOG.info("Input: %s (%s)", path, name)
    LOG.info("Host udev database present: %s", pathlib.Path("/run/udev/data").is_dir())


def parse_outputs(text):
    return [line.split()[0] for line in text.splitlines()
            if re.match(r"^\S+ connected(?:\s|$)", line)]


def apply_display(cfg, env):
    result = command(["xrandr", "--query"], env)
    LOG.info("Display report:\n%s", result.stdout.strip())
    outputs = parse_outputs(result.stdout)
    if not outputs:
        LOG.warning("No connected output. Waiting for display.")
        return ()
    target = outputs[0] if cfg["display_output"] == "auto" else cfg["display_output"]
    if target not in outputs:
        LOG.warning("Requested output not connected: %s", target)
        return tuple(outputs)
    args = ["xrandr", "--output", target]
    if cfg["resolution"] == "auto":
        args += ["--auto"]
    else:
        args += ["--mode", cfg["resolution"]]
        if cfg["refresh_rate"]:
            args += ["--rate", str(cfg["refresh_rate"])]
    result = command(args, env, check=False)
    if result.returncode:
        LOG.warning("Requested mode unavailable; keeping current mode: %s", result.stdout.strip())
    LOG.info("Active display mode:\n%s", command(["xrandr", "--current"], env).stdout.strip())
    return tuple(outputs)


def browser_args(cfg):
    args = ["gosu", "kiosk", "chromium", "--kiosk", "--ozone-platform=x11",
            "--no-first-run", "--no-default-browser-check", "--disable-dev-shm-usage",
            "--noerrdialogs", f"--user-data-dir={PROFILE}"]
    if cfg["software_rendering"]:
        args.append("--disable-gpu")
    return [*args, cfg["dashboard_url"]]


def wait_for_ha(cfg):
    url = cfg["dashboard_url"]
    for _ in range(60):
        if STOP.is_set():
            return False
        try:
            with urlopen(url, timeout=3):
                return True
        except HTTPError:
            return True  # Service is reachable; browser can present login.
        except (OSError, ValueError):
            STOP.wait(2)
    LOG.warning("HA did not answer yet; browser will still launch")
    return not STOP.is_set()


def prepare(env):
    user = pwd.getpwnam("kiosk")
    RUN.mkdir(mode=0o755, parents=True, exist_ok=True)
    PROFILE.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chown(PROFILE, user.pw_uid, user.pw_gid)
    PROFILE.chmod(0o700)
    # Grant browser only the host render-node group, never raw input or console.
    for node in glob.glob("/dev/dri/renderD*"):
        info = os.stat(node)
        if stat.S_ISCHR(info.st_mode) and info.st_gid != 0:
            gid = str(info.st_gid)
            group = command(["getent", "group", gid], check=False)
            if group.returncode:
                command(["groupadd", "-g", gid, f"renderhost{gid}"])
            command(["usermod", "-aG", gid, "kiosk"])
    authority = RUN / "Xauthority"
    authority.touch(mode=0o600)
    command(["xauth", "-f", str(authority), "add", DISPLAY, ".", secrets.token_hex(16)])
    os.chown(authority, user.pw_uid, user.pw_gid)
    authority.chmod(0o600)
    env.update(DISPLAY=DISPLAY, XAUTHORITY=str(authority), HOME="/home/kiosk",
               XDG_RUNTIME_DIR=str(RUN / "session"))
    session = RUN / "session"
    session.mkdir(mode=0o700, exist_ok=True)
    os.chown(session, user.pw_uid, user.pw_gid)


def run(cfg):
    xserver = manager = browser = None
    env = os.environ.copy()
    # Do not expose Supervisor's injected token to the browser or window manager.
    env.pop("SUPERVISOR_TOKEN", None)
    env.pop("HASSIO_TOKEN", None)
    prepare(env)
    diagnostics()
    config_file = RUN / "xorg.conf"
    config_file.write_text(xorg_config(cfg))
    try:
        xserver = spawn(["/usr/lib/xorg/Xorg", DISPLAY, "vt8", "-noreset",
                         "-nolisten", "tcp", "-auth", env["XAUTHORITY"],
                         "-config", str(config_file), "-logfile", str(RUN / "Xorg.log")], env | {"HOME": "/root"})
        for _ in range(30):
            if STOP.is_set():
                return
            if not alive(xserver):
                raise RuntimeError("Xorg exited; inspect Xorg messages")
            if command(["xset", "q"], env, check=False, timeout=5).returncode == 0:
                break
            STOP.wait(1)
        else:
            raise RuntimeError("Xorg did not become ready")
        LOG.info("Xorg input report:\n%s", command(["xinput", "--list"], env).stdout.strip())
        outputs = apply_display(cfg, env)
        if cfg["screen_timeout"]:
            command(["xset", "+dpms"], env, check=False)
            seconds = str(cfg["screen_timeout"])
            command(["xset", "dpms", seconds, seconds, seconds], env, check=False)
        else:
            command(["xset", "s", "off"], env, check=False)
            command(["xset", "-dpms"], env, check=False)
        manager = spawn(["gosu", "kiosk", "openbox"], env)
        if not wait_for_ha(cfg):
            return
        failures = 0
        while not STOP.is_set() and alive(xserver) and alive(manager):
            started = time.monotonic()
            LOG.info("Launching unprivileged Chromium with sandbox enabled")
            browser = spawn(browser_args(cfg), env)
            while alive(browser) and alive(xserver) and alive(manager) and not STOP.wait(10):
                try:
                    current = tuple(parse_outputs(command(["xrandr", "--query"], env).stdout))
                    if current != outputs:
                        outputs = apply_display(cfg, env)
                except (subprocess.SubprocessError, OSError):
                    LOG.warning("Display check failed; retrying")
            stop_process(browser)
            browser = None
            if STOP.is_set():
                break
            if not alive(xserver) or not alive(manager):
                raise RuntimeError("Display server/window manager exited")
            failures = failures + 1 if time.monotonic() - started < 60 else 0
            if failures >= 3:
                raise RuntimeError("Chromium repeatedly failed. Check sandbox and graphics logs; no insecure fallback.")
            STOP.wait(min(30, 2 ** (failures + 1)))
        if not STOP.is_set():
            raise RuntimeError("Display server/window manager exited")
    finally:
        for proc in (browser, manager, xserver):
            stop_process(proc)
        log_file = RUN / "Xorg.log"
        if log_file.exists():
            LOG.info("Xorg log tail:\n%s", "\n".join(log_file.read_text(errors="replace").splitlines()[-60:]))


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
