"""JSON-RPC 2.0 / MCP message handling, independent of HTTP and of the host app."""

import json

from .toolset import ToolError, check_arguments

SUPPORTED_PROTOCOLS = ("2025-06-18", "2025-03-26", "2024-11-05")

PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602
INTERNAL_ERROR = -32603


def _error(request_id, code, message):
    return {"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}}


def _result(request_id, result):
    return {"jsonrpc": "2.0", "id": request_id, "result": result}


class Protocol(object):
    """Turns one request body into (http_status, response_dict_or_None).

    ``run_on_main_thread`` is a callable taking a zero-argument function and
    returning its result; each app bridge supplies its own.
    """

    def __init__(self, toolset, server_name, server_version, run_on_main_thread, instructions=""):
        self.toolset = toolset
        self.server_name = server_name
        self.server_version = server_version
        self.run_on_main_thread = run_on_main_thread
        self.instructions = instructions

    def handle(self, body):
        try:
            message = json.loads(body.decode("utf-8") if isinstance(body, bytes) else body)
        except (ValueError, UnicodeDecodeError):
            return 400, _error(None, PARSE_ERROR, "Request body is not valid JSON")
        if not isinstance(message, dict):
            return 400, _error(None, INVALID_REQUEST, "Batch requests are not supported; send one JSON-RPC object")
        if message.get("jsonrpc") != "2.0":
            return 400, _error(message.get("id"), INVALID_REQUEST, "jsonrpc must be \"2.0\"")
        has_method = isinstance(message.get("method"), str)
        if "id" not in message:
            # A notification (or a stray response without an id): accept and say nothing.
            return 202, None
        request_id = message["id"]
        if not isinstance(request_id, (str, int)) or isinstance(request_id, bool):
            return 400, _error(None, INVALID_REQUEST, "id must be a string or an integer")
        if not has_method:
            # A response sent by the client to us; nothing to answer.
            return 202, None
        params = message.get("params")
        if params is None:
            params = {}
        if not isinstance(params, dict):
            return 200, _error(request_id, INVALID_PARAMS, "params must be an object")
        method = message["method"]
        if method == "initialize":
            return 200, _result(request_id, self._initialize(params))
        if method == "ping":
            return 200, _result(request_id, {})
        if method == "tools/list":
            return 200, _result(request_id, {"tools": self.toolset.describe_all()})
        if method == "tools/call":
            return 200, self._call(request_id, params)
        return 200, _error(request_id, METHOD_NOT_FOUND, "Method not found: %s" % method)

    def _initialize(self, params):
        asked = params.get("protocolVersion")
        version = asked if asked in SUPPORTED_PROTOCOLS else SUPPORTED_PROTOCOLS[0]
        result = {
            "protocolVersion": version,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": self.server_name, "version": self.server_version},
        }
        if self.instructions:
            result["instructions"] = self.instructions
        return result

    def _call(self, request_id, params):
        name = params.get("name")
        if not isinstance(name, str):
            return _error(request_id, INVALID_PARAMS, "params.name must be a string")
        tool = self.toolset.get(name)
        if tool is None:
            return _error(request_id, INVALID_PARAMS, "Unknown tool: %s" % name)
        try:
            arguments = check_arguments(tool.params, params.get("arguments"))
            if tool.main_thread:
                value = self.run_on_main_thread(lambda: tool.func(arguments))
            else:
                value = tool.func(arguments)
            text = json.dumps(value, ensure_ascii=False, default=str)
            return _result(request_id, {"content": [{"type": "text", "text": text}], "isError": False})
        except ToolError as problem:
            return _result(request_id, {"content": [{"type": "text", "text": str(problem)}], "isError": True})
        except Exception as problem:  # report, never crash the host application
            text = "%s: %s" % (type(problem).__name__, problem)
            return _result(request_id, {"content": [{"type": "text", "text": text}], "isError": True})
