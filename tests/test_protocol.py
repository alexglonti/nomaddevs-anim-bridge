import json
import unittest

import _paths  # noqa: F401
from nomaddevs_bridge import Protocol, ToolError, ToolSet


def make_protocol():
    tools = ToolSet()
    calls = {"main": 0}

    @tools.tool("echo", "Returns its text.", {"text": {"type": "string", "required": True}})
    def echo(args):
        return {"text": args["text"]}

    @tools.tool("refuse", "Always refuses.")
    def refuse(_args):
        raise ToolError("not today")

    @tools.tool("crash", "Always crashes.")
    def crash(_args):
        raise RuntimeError("boom")

    @tools.tool("off_thread", "Runs off the main thread.", main_thread=False)
    def off_thread(_args):
        return "ok"

    def run_on_main_thread(func):
        calls["main"] += 1
        return func()

    return Protocol(tools, "test-server", "1.2.3", run_on_main_thread, "Hello."), calls


def send(protocol, message):
    return protocol.handle(json.dumps(message).encode("utf-8"))


def call(protocol, name, arguments=None):
    params = {"name": name}
    if arguments is not None:
        params["arguments"] = arguments
    return send(protocol, {"jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": params})


class Messages(unittest.TestCase):
    def setUp(self):
        self.protocol, self.calls = make_protocol()

    def test_initialize(self):
        status, reply = send(self.protocol, {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-03-26"}})
        self.assertEqual(status, 200)
        result = reply["result"]
        self.assertEqual(result["protocolVersion"], "2025-03-26")
        self.assertEqual(result["serverInfo"], {"name": "test-server", "version": "1.2.3"})
        self.assertEqual(result["instructions"], "Hello.")

    def test_unknown_protocol_version_falls_back(self):
        _status, reply = send(self.protocol, {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "1999-01-01"}})
        self.assertEqual(reply["result"]["protocolVersion"], "2025-06-18")

    def test_notification_gets_202_and_no_body(self):
        self.assertEqual(send(self.protocol, {"jsonrpc": "2.0", "method": "notifications/initialized"}), (202, None))

    def test_notification_never_runs_a_tool(self):
        reply = send(self.protocol, {"jsonrpc": "2.0", "method": "tools/call", "params": {"name": "echo", "arguments": {"text": "x"}}})
        self.assertEqual(reply, (202, None))
        self.assertEqual(self.calls["main"], 0)

    def test_client_response_gets_202(self):
        self.assertEqual(send(self.protocol, {"jsonrpc": "2.0", "id": 4, "result": {}}), (202, None))

    def test_bad_json(self):
        status, reply = self.protocol.handle(b"{nope")
        self.assertEqual((status, reply["error"]["code"]), (400, -32700))

    def test_batch_is_refused(self):
        status, reply = send(self.protocol, [{"jsonrpc": "2.0", "id": 1, "method": "ping"}])
        self.assertEqual((status, reply["error"]["code"]), (400, -32600))

    def test_wrong_jsonrpc_and_id(self):
        self.assertEqual(send(self.protocol, {"jsonrpc": "1.0", "id": 1, "method": "ping"})[0], 400)
        self.assertEqual(send(self.protocol, {"jsonrpc": "2.0", "id": 1.5, "method": "ping"})[0], 400)
        self.assertEqual(send(self.protocol, {"jsonrpc": "2.0", "id": True, "method": "ping"})[0], 400)

    def test_ping_and_unknown_method(self):
        self.assertEqual(send(self.protocol, {"jsonrpc": "2.0", "id": "a", "method": "ping"})[1]["result"], {})
        reply = send(self.protocol, {"jsonrpc": "2.0", "id": 2, "method": "resources/list"})[1]
        self.assertEqual(reply["error"]["code"], -32601)

    def test_tools_list(self):
        reply = send(self.protocol, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"})[1]
        self.assertEqual([tool["name"] for tool in reply["result"]["tools"]], ["echo", "refuse", "crash", "off_thread"])


class Calls(unittest.TestCase):
    def setUp(self):
        self.protocol, self.calls = make_protocol()

    def test_call_runs_on_the_main_thread(self):
        _status, reply = call(self.protocol, "echo", {"text": "hi"})
        self.assertFalse(reply["result"]["isError"])
        self.assertEqual(json.loads(reply["result"]["content"][0]["text"]), {"text": "hi"})
        self.assertEqual(self.calls["main"], 1)

    def test_off_thread_tool_skips_the_main_thread(self):
        call(self.protocol, "off_thread")
        self.assertEqual(self.calls["main"], 0)

    def test_unknown_tool(self):
        reply = call(self.protocol, "run_python", {"code": "1"})[1]
        self.assertEqual(reply["error"]["code"], -32602)

    def test_bad_arguments_are_a_tool_error_and_the_tool_does_not_run(self):
        reply = call(self.protocol, "echo", {"text": "hi", "extra": 1})[1]
        self.assertTrue(reply["result"]["isError"])
        self.assertEqual(self.calls["main"], 0)

    def test_tool_error_and_crash_are_reported(self):
        refused = call(self.protocol, "refuse")[1]["result"]
        self.assertTrue(refused["isError"])
        self.assertEqual(refused["content"][0]["text"], "not today")
        crashed = call(self.protocol, "crash")[1]["result"]
        self.assertTrue(crashed["isError"])
        self.assertIn("RuntimeError", crashed["content"][0]["text"])


if __name__ == "__main__":
    unittest.main()
