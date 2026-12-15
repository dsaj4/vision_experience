import unittest
from unittest.mock import patch

from visiontree.context import public_query, sanitize
from visiontree.net import Unavailable, checked_ips, collect, fetch, page_from_bytes, page_type, public_url


class BoundaryTest(unittest.TestCase):
    def test_pasted_blocks_do_not_enter_the_brief(self):
        for raw in ("材料如下：内容 Marker", "工号：Marker，完成处理", "a\tb\tc\nMarker\tb\tc",
                    "name,field,score\nMarker,T,0", "> 引用\nMarker", "```\nMarker\n```", "|列名|\nMarker",
                    "-----BEGIN PRIVATE KEY-----\nMarker", "my name is Marker", "原始文本：Marker"):
            with self.subTest(raw=raw):
                sanitized = sanitize("要比较材料。\n" + raw)
                self.assertIn("比较", sanitized)
                self.assertNotIn("Marker", sanitized)
        self.assertFalse(public_query("categorize data abc23", ["abc23 sample"]))

    def test_only_brief(self):
        text = sanitize("安排一次工作坊，联系人：小明，邮箱 j@a.com，材料：用户稿 xyz")
        self.assertIn("工作坊", text)
        for secret in ("小明", "j@a.com", "xyz"):
            self.assertNotIn(secret, text)
        for unsafe in ("https://example.com", "x@y.edu", "my password here", "record 13700111",
                       "星河 设计", "one two three four five"):
            self.assertFalse(public_query(unsafe, ["one two three four five six"]))
        self.assertEqual(public_query("Workshop planning guide", []), "workshop planning guide")

    def test_public_links(self):
        self.assertEqual(public_url("https://a.org/guide#ref"), "https://a.org/guide")
        for url in ("file:///C:/", "https://a.org@host.com/", "https://a.net:8080/",
                    "https://internal.lan/", "https://localhost/", "https://127.0.0.1/",
                    "https://[::1]/", "https://2130706433/", "https://x.org\\@host.com"):
            with self.subTest(url=url), self.assertRaises(Unavailable):
                public_url(url)
        for value in ("10.0.1.2", "169.254.3.4", "127.0.0.1", "0.0.0.0", "192.168.2.3",
                      "198.18.1.1", "224.0.0.1", "::ffff:127.0.0.1"):
            with self.assertRaises(Unavailable):
                checked_ips(["1.1.1.1", value])

    @patch("visiontree.net.read_ip", return_value="https://other.org/")
    @patch("visiontree.net.resolve", side_effect=[["1.1.1.1"], Unavailable("non_public")])
    def test_redirect_rechecked(self, resolve, read):
        with self.assertRaisesRegex(Unavailable, "non_public"):
            fetch("https://a.org/")
        self.assertEqual(resolve.call_count, 2)
        self.assertEqual(read.call_count, 1)

    def test_byte_and_wall_limits(self):
        with self.assertRaisesRegex(Unavailable, "too_large"):
            collect([b"123", b"45"], float("inf"), 4)
        with self.assertRaisesRegex(Unavailable, "timeout"):
            collect([b"123"], 0, 4)

    def test_declared_binary_requires_both_pdf_suffix_and_signature(self):
        url = "https://repository.edu/files/guide.pdf?download=1"
        mime = page_type(url, "application/octet-stream, application/octet-stream")
        self.assertEqual(mime, "application/pdf")
        self.assertEqual(page_from_bytes(url, mime, b"%PDF-1.7").content_type, "application/pdf")
        with self.assertRaises(Unavailable):
            page_type("https://example.org/file", "application/octet-stream")
        with self.assertRaises(Unavailable):
            page_type(url, "application/pdf, text/html")
        with self.assertRaises(Unavailable):
            page_from_bytes(url, mime, b"<html>not the expected file")
