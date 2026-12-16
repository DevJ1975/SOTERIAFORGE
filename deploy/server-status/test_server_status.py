"""Tests for the Forge Server Status MCP server: python3 -m unittest -v"""
import json
import os
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

os.environ.setdefault("HOST_PROC", "/proc")
os.environ.setdefault("HOST_ROOT", "/")
import server_status as ss  # noqa: E402

TOKEN = "a" * 40


class Fake(ss.Collector):
    def __init__(self):
        super().__init__()
        self.snapshot = {"cpu": {"percent": 12.5}}
        self.containers = [{"name": "api", "state": "running"}]


class RpcTests(unittest.TestCase):
    def test_initialize_echoes_supported_version(self):
        r = ss.handle_rpc({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                           "params": {"protocolVersion": "2025-03-26"}}, Fake())
        self.assertEqual(r["result"]["protocolVersion"], "2025-03-26")
        self.assertIn("tools", r["result"]["capabilities"])

    def test_unknown_version_falls_back(self):
        r = ss.handle_rpc({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                           "params": {"protocolVersion": "1999-01-01"}}, Fake())
        self.assertEqual(r["result"]["protocolVersion"], ss.SUPPORTED_PROTOCOLS[0])

    def test_notification_has_no_reply(self):
        self.assertIsNone(ss.handle_rpc({"jsonrpc": "2.0", "method": "notifications/initialized"}, Fake()))

    def test_tool_is_read_only_with_no_args(self):
        tools = ss.handle_rpc({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}, Fake())["result"]["tools"]
        self.assertEqual([t["name"] for t in tools], ["get_server_status"])
        self.assertTrue(tools[0]["annotations"]["readOnlyHint"])
        self.assertEqual(tools[0]["inputSchema"]["properties"], {})

    def test_call_returns_structured_and_text(self):
        r = ss.handle_rpc({"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                           "params": {"name": "get_server_status", "arguments": {}}}, Fake())["result"]
        self.assertEqual(r["structuredContent"]["cpu"]["percent"], 12.5)
        self.assertEqual(json.loads(r["content"][0]["text"])["containers"][0]["name"], "api")

    def test_unknown_tool_and_method(self):
        self.assertEqual(ss.handle_rpc({"jsonrpc": "2.0", "id": 4, "method": "tools/call",
                                        "params": {"name": "rm_rf"}}, Fake())["error"]["code"], -32602)
        self.assertEqual(ss.handle_rpc({"jsonrpc": "2.0", "id": 5, "method": "nope"}, Fake())["error"]["code"], -32601)


class MetricTests(unittest.TestCase):
    def test_cpu_delta(self):
        d = ss.cpu_delta([0] * 8, [50, 0, 10, 30, 5, 0, 0, 5])
        self.assertEqual(d["percent"], 65.0)
        self.assertEqual(d["steal"], 5.0)
        self.assertEqual(d["iowait"], 5.0)

    def test_container_row_hides_secrets(self):
        row = ss.container_row({"Id": "abcdef1234567890", "Names": ["/forge-api-1"], "Image": "forge/api@sha256:x",
                                "State": "running", "Status": "Up 3 hours (healthy)",
                                "Labels": {"com.docker.compose.service": "api", "SECRET": "x"}})
        self.assertEqual(row["health"], "healthy")
        self.assertEqual(row["image"], "forge/api")
        self.assertNotIn("x", json.dumps(row).replace("abcdef", "").replace("hex", ""))

    def test_parse_checks(self):
        self.assertEqual(ss.parse_checks("API=https://a/health; bad ;X=ftp://no"), [("API", "https://a/health")])


class HttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), ss.make_handler(Fake(), TOKEN, [], ss.RateLimiter(5)))
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.srv.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def post(self, path, body, ip="10.0.0.1"):
        req = urllib.request.Request(self.base + path, data=json.dumps(body).encode(), method="POST",
                                     headers={"Content-Type": "application/json", "X-Real-Ip": ip})
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            return e.code, e.read()

    def test_wrong_token_is_404(self):
        self.assertEqual(self.post("/mcp/" + "b" * 40, {})[0], 404)

    def test_right_token_lists_tools(self):
        code, body = self.post(f"/mcp/{TOKEN}", {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, ip="10.0.0.2")
        self.assertEqual(code, 200)
        self.assertIn(b"get_server_status", body)

    def test_rate_limit(self):
        codes = [self.post(f"/mcp/{TOKEN}", {"jsonrpc": "2.0", "id": 1, "method": "ping"}, ip="10.0.0.3")[0]
                 for _ in range(7)]
        self.assertEqual(codes[:5], [200] * 5)
        self.assertEqual(codes[-1], 429)

    def test_allowlist(self):
        srv = ThreadingHTTPServer(("127.0.0.1", 0), ss.make_handler(Fake(), TOKEN, ss.parse_cidrs("160.79.104.0/21"),
                                                                     ss.RateLimiter(50)))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        base, self.base = self.base, f"http://127.0.0.1:{srv.server_address[1]}"
        try:
            body = {"jsonrpc": "2.0", "id": 1, "method": "ping"}
            self.assertEqual(self.post(f"/mcp/{TOKEN}", body, ip="8.8.8.8")[0], 403)
            self.assertEqual(self.post(f"/mcp/{TOKEN}", body, ip="160.79.104.10")[0], 200)
        finally:
            self.base = base
            srv.shutdown()


if __name__ == "__main__":
    unittest.main()
