import importlib.util
import pathlib
import unittest
from unittest.mock import patch

path = pathlib.Path(__file__).resolve().parents[1] / "nord_kiosk" / "kiosk.py"
spec = importlib.util.spec_from_file_location("kiosk", path)
kiosk = importlib.util.module_from_spec(spec)
spec.loader.exec_module(kiosk)


class ConfigurationTests(unittest.TestCase):
    def test_defaults(self):
        self.assertEqual(kiosk.validate({})["dashboard_url"], "http://homeassistant")
    def test_120hz(self):
        self.assertEqual(kiosk.validate({"refresh_rate": 120, "resolution": "1920x1080"})["refresh_rate"], 120)
    def test_rate_requires_mode(self):
        with self.assertRaises(ValueError):
            kiosk.validate({"refresh_rate": 120})
    def test_url_credentials_rejected(self):
        for url in ["file:///tmp/test", "http://user:pass@homeassistant:8123", "http://homeassistant:8123/?token=abc"]:
            with self.subTest(url=url), self.assertRaises(ValueError):
                kiosk.validate({"dashboard_url": url})
    def test_device_injection_rejected(self):
        for value in ["../event1", "event26", 'event1"\nEndSection']:
            with self.subTest(value=value), self.assertRaises(ValueError):
                kiosk.validate({"touch_device": value})
    def test_bad_output(self):
        with self.assertRaises(ValueError):
            kiosk.validate({"display_output": "--foo bar"})
    def test_browser_sandbox_not_disabled(self):
        args = kiosk.browser_args(kiosk.validate({}))
        self.assertEqual(args[:5], ["gosu", "kiosk", "dbus-run-session", "--", "chromium"])
        for flag in ["--no-sandbox", "--disable-setuid-sandbox", "--remote-debugging-port=9222", "--disable-web-security"]:
            self.assertNotIn(flag, args)
    def test_software_rendering(self):
        self.assertIn("--disable-gpu", kiosk.browser_args(kiosk.validate({"software_rendering": True})))
    def test_wayland_browser(self):
        self.assertIn("--ozone-platform=wayland", kiosk.browser_args(kiosk.validate({})))
    def test_offline_screen(self):
        cfg = kiosk.validate({"test_screen": True})
        self.assertEqual(kiosk.browser_args(cfg)[-1], kiosk.TEST_URL)
        with patch.object(kiosk, "urlopen") as probe:
            self.assertTrue(kiosk.wait_for_ha(cfg))
            probe.assert_not_called()
    def test_invalid_test_screen(self):
        with self.assertRaises(ValueError):
            kiosk.validate({"test_screen": "true"})
    def test_touch_reconnect(self):
        monitor = kiosk.TouchReconnect(frozenset({"device1"}))
        self.assertFalse(monitor.observe(frozenset({"device1"})))
        self.assertFalse(monitor.observe(frozenset()))
        self.assertFalse(monitor.observe(frozenset({"device1"})))
        self.assertFalse(monitor.observe(frozenset({"device1"})))
        self.assertTrue(monitor.observe(frozenset({"device1"})))
    def test_touch_reconnect_no_initial_device(self):
        monitor = kiosk.TouchReconnect(frozenset())
        self.assertFalse(monitor.observe(frozenset()))
        self.assertFalse(monitor.observe(frozenset({"device2"})))
        self.assertFalse(monitor.observe(frozenset({"device2"})))
        self.assertTrue(monitor.observe(frozenset({"device2"})))
    def test_removal_of_one_of_two_does_not_restart(self):
        monitor = kiosk.TouchReconnect(frozenset({"device1", "device2"}))
        for _ in range(5):
            self.assertFalse(monitor.observe(frozenset({"device1"})))
    def test_experimental_desktop(self):
        cfg = kiosk.validate({"desktop_mode": True, "screen_timeout": 60})
        text = kiosk.weston_config(cfg, "HDMI-A-2")
        self.assertIn("desktop-shell.so", text)
        self.assertIn("locking=false", text)
        self.assertIn("keymap_layout=dk", text)
        self.assertIn("--enable-wayland-ime", kiosk.browser_args(cfg))
        self.assertIn("--wayland-text-input-version=1", kiosk.browser_args(cfg))
        self.assertNotIn("--wayland-text-input-version=1", kiosk.browser_args(kiosk.validate({})))
    def test_google_setup_is_separate(self):
        cfg = kiosk.validate({"desktop_mode": True, "google_keyboard": "setup"})
        args = kiosk.browser_args(cfg)
        self.assertEqual(args[1], "keyboardtest")
        self.assertIn("--start-maximized", args)
        self.assertNotIn("--kiosk", args)
        self.assertIn("--disable-wayland-ime", args)
        self.assertIn(f"--user-data-dir={kiosk.GOOGLE_PROFILE}", args)
        self.assertEqual(args[-1], kiosk.GOOGLE_TEST_URL)
        with patch.object(kiosk, "urlopen") as probe:
            self.assertTrue(kiosk.wait_for_ha(cfg))
            probe.assert_not_called()
    def test_google_kiosk(self):
        cfg = kiosk.validate({"desktop_mode": True, "google_keyboard": "kiosk"})
        args = kiosk.browser_args(cfg)
        self.assertIn("--kiosk", args)
        self.assertEqual(args[-1], kiosk.GOOGLE_TEST_URL)
    def test_google_policy(self):
        policy = kiosk.google_policy()
        ext = policy["ExtensionSettings"]
        self.assertEqual(ext["*"]["installation_mode"], "blocked")
        self.assertEqual(ext[kiosk.GOOGLE_ID]["installation_mode"], "force_installed")
        self.assertEqual(ext[kiosk.GOOGLE_ID]["runtime_allowed_hosts"], ["http://127.0.0.1"])
        self.assertEqual(policy["URLBlocklist"], ["*"])
    def test_google_invalid(self):
        for cfg in [{"google_keyboard": "unknown"}, {"google_keyboard": "setup"}]:
            with self.assertRaises(ValueError):
                kiosk.validate(cfg)
    def test_nord_keyboard_option(self):
        cfg = kiosk.validate({"desktop_mode": True, "nord_keyboard": True})
        self.assertIn("path=/usr/local/libexec/nord-keyboard", kiosk.weston_config(cfg, None))
        cfg = kiosk.validate({"desktop_mode": True})
        self.assertIn("path=/usr/libexec/weston-keyboard", kiosk.weston_config(cfg, None))
        with self.assertRaises(ValueError):
            kiosk.validate({"nord_keyboard": True})
    def test_weston_mode(self):
        cfg = kiosk.validate({"resolution": "1920x1080", "refresh_rate": 120})
        text = kiosk.weston_config(cfg, "HDMI-A-1")
        self.assertIn("mode=1920x1080@120", text)
        self.assertIn("shell=kiosk-shell.so", text)
    def test_weston_defaults(self):
        text = kiosk.weston_config(kiosk.validate({}), "HDMI-A-1")
        self.assertIn("idle-time=0", text)
        self.assertNotIn("mode=", text)


if __name__ == "__main__":
    unittest.main()
