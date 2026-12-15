import json
import threading
import unittest

import requests

from visiontree.server import create


class ServiceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = create(port=0, offline=True)
        cls.url = f"http://127.0.0.1:{cls.server.server_port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.client = requests.Session()
        cls.client.trust_env = False

    @classmethod
    def tearDownClass(cls):
        cls.client.close()
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=3)

    def test_assets_only(self):
        self.assertEqual(self.server.server_address[0], "127.0.0.1")
        root = self.client.get(self.url + "/")
        self.assertEqual(root.status_code, 200)
        self.assertIn("frame-ancestors 'none'", root.headers["Content-Security-Policy"])
        self.assertIn("no-store", root.headers["Cache-Control"])
        for path in ("/.git", "/.env", "/dev/local/log", "/sources/local/originals/",
                     "/api/status?key=1", "/../.git", "/%2e%2e/.env"):
            self.assertEqual(self.client.get(self.url + path).status_code, 404, path)

    def test_origin_and_body_validation(self):
        url = self.url + "/api/discover"
        for headers in ({"Host": "other.example"}, {"Origin": "null"}, {"Origin": "https://a.org"},
                        {"Sec-Fetch-Site": "cross-site"}):
            self.assertEqual(self.client.post(url, headers=headers, json={}).status_code, 403)
        self.assertEqual(self.client.post(url, data="{}").status_code, 415)
        self.assertEqual(self.client.post(url, json={"context": "a" * 65550}).status_code, 413)
        for bad in (None, "", {}, {"context": ["a"]}, {"context": "a", "history": [12]},
                    {"context": "a", "legacy_task": "P"}, {"context": "a", "expectation": "hint"},
                    {"context": "a", "url": "https://example.com/"}):
            response = self.client.post(url, data=json.dumps(bad), headers={"Content-Type": "application/json"})
            self.assertEqual(response.status_code, 400, bad)

    def test_bare_navigation_only_and_no_config_values(self):
        headers = {"Sec-Fetch-Site": "cross-site", "Sec-Fetch-Mode": "navigate", "Sec-Fetch-Dest": "document"}
        self.assertEqual(self.client.get(self.url + "/", headers=headers).status_code, 200)
        self.assertEqual(self.client.get(self.url + "/api/status", headers=headers).status_code, 403)
        self.assertEqual(self.client.get(self.url + "/app.js", headers=headers).status_code, 403)
        self.assertEqual(self.client.get(self.url + "/api/status").json(),
                         {"service": "VisionTree", "offline": True, "library": True, "configured": False})

    def test_stream_has_progress_and_final(self):
        url = self.url + "/api/discover"
        payload = {"context": "能帮我安排一下吗？"}
        response = self.client.post(url, json=payload, headers={"Accept": "application/x-ndjson"})
        events = [json.loads(s) for s in response.content.splitlines()]
        self.assertEqual(events[0]["type"], "progress")
        self.assertEqual(events[-1]["data"]["status"], "needs_context")
        self.assertEqual(self.client.post(url, json=payload).json()["status"], "needs_context")
