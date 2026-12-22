import http.client
import json
import socket
import unittest

import _paths  # noqa: F401
from nomaddevs_bridge import BridgeServer, Protocol, ToolSet
from nomaddevs_bridge import httpd


def free_port():
    probe = socket.socket()
    probe.bind(("127.0.0.1", 0))
    port = probe.getsockname()[1]
    probe.close()
    return port


class HttpSafety(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tools = ToolSet()
        tools.tool("ping_tool", "Answers.")(lambda args: "pong")
        cls.port = free_port()
        cls.server = BridgeServer(Protocol(tools, "test-server", "0.0.0", lambda func: func()), cls.port)
        cls.server.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.stop()

    def request(self, method, path, body=None, headers=None, host=None):
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        connection.putrequest(method, path, skip_host=True)
        connection.putheader("Host", host or "127.0.0.1:%d" % self.port)
        payload = None
        if body is not None:
            payload = body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")
            connection.putheader("Content-Length", str(len(payload)))
        for key, value in (headers or {}).items():
            connection.putheader(key, value)
        connection.endheaders(payload)
        response = connection.getresponse()
        data = response.read()
        connection.close()
        return response, data

    def post(self, body, headers=None, **more):
        merged = {"Content-Type": "application/json"}
        merged.update(headers or {})
        return self.request("POST", "/mcp", body, merged, **more)

    def assert_no_cors(self, response):
        for name, _value in response.getheaders():
            self.assertFalse(name.lower().startswith("access-control-"), name)

    def test_binds_loopback_only(self):
        self.assertEqual(httpd.BIND_ADDRESS, "127.0.0.1")
        self.assertEqual(self.server._httpd.server_address[0], "127.0.0.1")

    def test_health(self):
        response, data = self.request("GET", "/health")
        self.assertEqual(response.status, 200)
        self.assertEqual(json.loads(data)["tools"], 1)
        self.assert_no_cors(response)

    def test_tool_call(self):
        response, data = self.post({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "ping_tool"}})
        self.assertEqual(response.status, 200)
        self.assertEqual(json.loads(data)["result"]["content"][0]["text"], '"pong"')
        self.assert_no_cors(response)

    def test_origin_is_refused_everywhere(self):
        for origin in ("https://example.com", "http://127.0.0.1:%d" % self.port, "null"):
            response, _data = self.post({"jsonrpc": "2.0", "id": 1, "method": "ping"}, {"Origin": origin})
            self.assertEqual(response.status, 403, origin)
            self.assert_no_cors(response)
        response, _data = self.request("GET", "/health", headers={"Origin": "https://example.com"})
        self.assertEqual(response.status, 403)

    def test_preflight_is_refused_without_cors(self):
        response, _data = self.request("OPTIONS", "/mcp", headers={"Origin": "https://example.com", "Access-Control-Request-Method": "POST"})
        self.assertEqual(response.status, 403)
        self.assert_no_cors(response)

    def test_foreign_host_header_is_refused(self):
        for host in ("evil.example:%d" % self.port, "127.0.0.1:1", "example.com"):
            response, _data = self.request("GET", "/health", host=host)
            self.assertEqual(response.status, 403, host)

    def test_localhost_host_header_is_accepted(self):
        response, _data = self.request("GET", "/health", host="localhost:%d" % self.port)
        self.assertEqual(response.status, 200)

    def test_notification_is_202_with_no_body(self):
        response, data = self.post({"jsonrpc": "2.0", "method": "notifications/initialized"})
        self.assertEqual(response.status, 202)
        self.assertEqual(data, b"")
        self.assertEqual(response.getheader("Content-Length"), "0")

    def test_content_type_must_be_json(self):
        response, _data = self.post({"jsonrpc": "2.0", "id": 1, "method": "ping"}, {"Content-Type": "text/plain"})
        self.assertEqual(response.status, 415)

    def test_oversized_body_is_refused(self):
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        connection.putrequest("POST", "/mcp")
        connection.putheader("Content-Type", "application/json")
        connection.putheader("Content-Length", str(httpd.MAX_BODY_BYTES + 1))
        connection.endheaders()
        self.assertEqual(connection.getresponse().status, 413)
        connection.close()

    def test_other_paths_and_methods(self):
        self.assertEqual(self.request("GET", "/")[0].status, 404)
        self.assertEqual(self.request("GET", "/mcp")[0].status, 405)
        self.assertEqual(self.request("POST", "/health", {}, {"Content-Type": "application/json"})[0].status, 404)
        self.assertEqual(self.request("DELETE", "/mcp")[0].status, 405)


class Ports(unittest.TestCase):
    def test_privileged_port_is_refused(self):
        with self.assertRaises(ValueError):
            BridgeServer(Protocol(ToolSet(), "x", "0", lambda func: func()), 80)


if __name__ == "__main__":
    unittest.main()
