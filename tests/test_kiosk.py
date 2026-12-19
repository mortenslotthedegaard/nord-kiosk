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
    def test_connected_outputs(self):
        self.assertEqual(kiosk.parse_outputs("HDMI-1 connected primary 1920x1080\n   1920x1080 120.0*\nDP-1 disconnected\nDP-2 connected"), ["HDMI-1", "DP-2"])
    @patch("os.path.exists", return_value=True)
    def test_static_input_config(self, _exists):
        text = kiosk.xorg_config(kiosk.validate({"gpu_device": "card0", "touch_device": "event5", "keyboard_device": "event3"}))
        self.assertIn('Option "AutoAddDevices" "false"', text)
        self.assertIn('/dev/input/event5', text)
        self.assertIn('/dev/input/event3', text)


if __name__ == "__main__":
    unittest.main()
