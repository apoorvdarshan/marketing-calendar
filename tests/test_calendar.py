"""Adding, showing and clearing posts, in a throwaway folder: python3 -m unittest discover tests"""
import datetime as dt
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

os.environ["MARKETING_CALENDAR_DATA"] = str(Path(tempfile.mkdtemp()) / "data")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import add  # noqa: E402
import config  # noqa: E402
import server  # noqa: E402

DAY = (dt.date.today() + dt.timedelta(days=3)).isoformat()
POST = {"date": DAY, "time": "09:30", "product": "Loaf", "platform": "X", "title": "Fresh bread", "text": "Out now", "status": "automation"}


class Calendar(unittest.TestCase):
    def setUp(self):
        for f in (config.SCHEDULE, server.HIDDEN, server.CONFIRMED, server.LEGACY, config.DATA_DIR / "calendar.json"):
            f.unlink(missing_ok=True)
        with mock.patch("builtins.print"):
            add.main([json.dumps(POST)])

    def test_an_update_keeps_the_rest_of_the_post(self):
        with mock.patch("builtins.print"):
            add.main([json.dumps({**{k: POST[k] for k in ("date", "product", "platform", "title")}, "status": "posted", "url": "https://x.com/a/status/1"})])
        (post,) = server.items()
        self.assertEqual((post["state"], post["text"], post["time"]), ("posted", "Out now", "09:30"))

    def test_an_automation_past_its_time_is_missed(self):
        past = (config.now() - dt.timedelta(hours=2))
        with mock.patch("builtins.print"):
            add.main([json.dumps({**POST, "date": past.date().isoformat(), "time": past.strftime("%H:%M"), "title": "Late"})])
        self.assertEqual({i["title"]: i["state"] for i in server.items()}, {"Late": "missed", "Fresh bread": "upcoming"})

    def test_time_zone_setting(self):
        (config.DATA_DIR / "calendar.json").write_text('{"timezone": "Asia/Tokyo"}')
        self.assertEqual(config.now().utcoffset(), dt.timedelta(hours=9))
        (config.DATA_DIR / "calendar.json").write_text('{"timezone": "Nowhere/Land"}')
        self.assertEqual(config.now().utcoffset(), dt.datetime.now().astimezone().utcoffset())

    def test_old_log_lines_name_only_your_own_apps(self):
        server.LEGACY.write_text(f"{DAY}\tX\tSCHEDULED ({DAY} 10:00 IST): Loaf is here\thttps://x.com\tby hand\n")
        self.assertEqual(server.legacy()[0]["product"], "Other")
        (config.DATA_DIR / "calendar.json").write_text('{"legacy": [["loaf", "Loaf"]]}')
        self.assertEqual(server.legacy()[0]["product"], "Loaf")
        self.assertEqual([i["title"] for i in server.items()], ["Fresh bread"])   # the page shows schedule.jsonl only

    def test_page_answers_only_itself(self):
        with mock.patch.object(server, "PORT", 0):
            http = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
            server.PORT = http.server_port
            threading.Thread(target=http.serve_forever, daemon=True).start()
            base = f"http://127.0.0.1:{server.PORT}"
            page = urllib.request.urlopen(base).read().decode()
            self.assertIn("Fresh bread", page)
            self.assertNotIn("/*DATA*/null", page)
            config.MEDIA.mkdir(parents=True, exist_ok=True)
            cover = config.MEDIA / "test-cover.jpg"
            cover.write_bytes(b"not a picture")
            self.addCleanup(cover.unlink)
            with mock.patch.object(add, "small", return_value=None):   # a cover that cannot be shrunk is still shown
                self.assertEqual(urllib.request.urlopen(base + "/thumb?h=96&p=test-cover.jpg").read(), b"not a picture")
            for wrong in ("h=5000&p=test-cover.jpg", "h=96&p=../schedule.jsonl"):
                with self.assertRaises(urllib.error.HTTPError) as missing:
                    urllib.request.urlopen(base + "/thumb?" + wrong)
                self.assertEqual(missing.exception.code, 404)
            clear = json.dumps({"ids": [server.items()[0]["id"]]}).encode()
            with self.assertRaises(urllib.error.HTTPError) as refused:
                urllib.request.urlopen(urllib.request.Request(base + "/clear", clear, {"Origin": "https://evil.example"}))
            self.assertEqual(refused.exception.code, 403)
            urllib.request.urlopen(urllib.request.Request(base + "/clear", clear))
            self.assertEqual(server.items(), [])
            http.shutdown()
            http.server_close()


if __name__ == "__main__":
    unittest.main()
