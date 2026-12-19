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
        self.assertEqual(kiosk.validate({})["dashboard_url"], "http://homeassistant:8123")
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
        self.assertEqual(args[:3], ["gosu", "kiosk", "chromium"])
        for flag in ["--no-sandbox", "--disable-setuid-sandbox", "--remote-debugging-port=9222", "--disable-web-security"]:
            self.assertNotIn(flag, args)
    def test_software_rendering(self):
        self.assertIn("--disable-gpu", kiosk.browser_args(kiosk.validate({"software_rendering": True})))
    def test_wayland_browser(self):
        self.assertIn("--ozone-platform=wayland", kiosk.browser_args(kiosk.validate({})))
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
