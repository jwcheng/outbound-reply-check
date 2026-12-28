import contextlib
import csv
import io
import json
import os
import tempfile
import unittest
from unittest import mock

import reply_check as rc

HERE = os.path.dirname(os.path.abspath(__file__))
CONVS = os.path.join(HERE, "sample", "conversations.json")
LEADS = os.path.join(HERE, "sample", "leads.json")


def run(*args):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = rc.main(list(args))
    return code, out.getvalue()


class ReplyCheck(unittest.TestCase):
    def setUp(self):
        self.convs = rc.load_conversations([CONVS])
        with open(LEADS, encoding="utf-8") as f:
            self.leads = json.load(f)

    def test_finds_repliers_and_says_how(self):
        found = {r["name"]: r["matched_by"] for r in rc.find_overlap(self.convs, self.leads)}
        self.assertEqual(found, {"Ada Example": "linkedin", "Ben Sample": "name and company", "Dev Testcase": "name only"})

    def test_reply_counts_even_if_you_wrote_last(self):
        self.assertTrue(rc.has_reply(next(c for c in self.convs if c["id"] == "c2")))

    def test_matches_by_email(self):
        conv = {"id": "x", "lastMessageSender": rc.THEM, "correspondentProfile": {"enrichedEmailAddress": "Ada@Northwind.example"}}
        self.assertEqual(rc.match(conv, self.leads[0]), "email")

    def test_blank_profiles_never_match(self):
        self.assertIsNone(rc.match({"correspondentProfile": {}}, {"email": "", "first_name": "", "last_name": "", "payload": {}}))

    def test_duplicate_pages_count_once(self):
        self.assertEqual(len(rc.load_conversations([CONVS, CONVS])), 4)

    def test_warns_about_cut_off_history(self):
        self.assertTrue(rc.cut_short({"totalMessages": 5, "messages": [{}]}))

    def test_command_line_and_csv(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "out.csv")
            code, text = run("--conversations", CONVS, "--leads", LEADS, "--out", path)
            with open(path, encoding="utf-8") as f:
                rows = list(csv.DictReader(f))
        self.assertEqual(code, 1)
        self.assertEqual(len(rows), 3)
        self.assertIn("check by hand", text)

    def test_reads_every_page_from_instantly(self):
        pages = [{"items": [{"id": 1}], "next_starting_after": "a"}, {"items": [{"id": 2}]}]
        sent = []

        def fake(req, timeout):
            sent.append(json.loads(req.data))
            return io.BytesIO(json.dumps(pages[len(sent) - 1]).encode())

        with mock.patch("urllib.request.urlopen", fake):
            leads = rc.fetch_leads("abc", "key")
        self.assertEqual([lead["id"] for lead in leads], [1, 2])
        self.assertEqual(sent[1]["starting_after"], "a")


if __name__ == "__main__":
    unittest.main()
