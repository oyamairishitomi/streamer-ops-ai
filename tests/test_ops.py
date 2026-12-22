import unittest
from datetime import datetime, timedelta
from unittest.mock import Mock

from src.metrics import Alarm, measure, summarize
from src.demo import demo
from src.notion import Notion


class Checks(unittest.TestCase):
    def test_unknown(self):
        result = measure(dict(a="C", b="W", c="?"))
        self.assertEqual((result["rate"], result["waiting"], result["unknown"]), (.5, 1, 1))
        self.assertIsNone(measure(dict(a="?"))["rate"])

    def test_identity(self):
        old = dict(a="W", b="W", c="W", d="W", e="C")
        new = dict(a="C", b="W", c="?", e="W", f="C")
        result = measure(new, old)
        self.assertEqual((result["eligible"], result["transition"]), (2, .5))
        self.assertIsNone(measure(dict(z="C"), old)["transition"])

    def events(self, rates):
        alarm = Alarm()
        return [alarm.observe(datetime(2025, 1, 1) + timedelta(minutes=i*5), rate)
                for i, rate in enumerate(rates) if rate != "gap"]

    def test_edges(self):
        rates = [.65, .649, .55, .55, .55, .549, .549, .549, 0, None, .749, .75, .8]
        self.assertEqual(self.events(rates),
                         [None, "warning", None, None, None, None, None, "alert",
                          None, None, None, "recovered", None])

    def test_warning_recovery(self):
        self.assertEqual(self.events([.6, .65, .6, .75, .54]),
                         ["warning", None, None, "recovered", "warning"])

    def test_interruption(self):
        for mid in (None, "gap", .55):
            with self.subTest(mid=mid):
                events = self.events([0, 0, mid, 0, 0, 0])
                self.assertEqual(events[:-1], ["warning"] + [None] * (len(events) - 2))
                self.assertEqual(events[-1], "alert")

    def test_monthly(self):
        history, totals = demo()
        self.assertEqual([(r["at"][11:16], r["event"]) for r in history if r["event"]],
                         [("10:00", "warning"), ("10:15", "alert"), ("10:20", "recovered")])
        self.assertEqual(len(totals), 3)
        self.assertEqual([r["hourly"] for r in totals], [900, 1200, 0])
        self.assertEqual(totals[1]["waiting"], 75)

    def test_validation(self):
        key = dict(day="2025-01-01", platform="Platform A")
        work = [dict(key, online_min=0, connected_min=0)]
        sales = [dict(key, amount=0)]
        self.assertIsNone(summarize(work, sales)[0]["hourly"])
        with self.assertRaises(ValueError):
            summarize(work, [])
        work[0]["connected_min"] = 1
        with self.assertRaises(ValueError):
            summarize(work, sales)

    def test_sync(self):
        first, second = demo()[0][:2]
        client = Notion.__new__(Notion)
        client.source = "sample"
        title = [{"plain_text": first["platform"] + "|" + first["at"]}]
        item = {"properties": {"Key": {"title": title}}}
        client.post = Mock(side_effect=[
            dict(results=[], has_more=True, next_cursor="next"),
            dict(results=[item], has_more=False), {}])
        self.assertEqual(client.sync([first, second, second]), 1)
        self.assertEqual(client.post.call_args_list[1].args[1]["start_cursor"], "next")
        self.assertEqual(client.post.call_args.args[0], "pages")

    def test_http(self):
        from io import BytesIO
        from src.dashboard import Handler, render

        request = Mock()
        request.makefile.return_value = BytesIO(b"GET / HTTP/1.0\r\n\r\n")
        Handler(request, ("localhost", 0), Mock(page=render()))
        response = b"".join(call.args[0] for call in request.sendall.call_args_list).decode()
        self.assertTrue(response.startswith("HTTP/1.0 200"))
        for word in ("配信30分／休憩5分", "注意", "危険警報", "回復", "1,200", "配信ノート"):
            self.assertIn(word, response)
