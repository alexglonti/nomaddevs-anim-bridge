"""Tool registry and argument checking.

A bridge exposes a fixed list of tools. Each tool has a name, a description,
a JSON-Schema-like parameter spec and a Python function. Arguments are checked
against the spec before the function runs, and unknown arguments are refused,
so a tool only ever receives the values it declared.
"""

_TYPES = {
    "string": (str,),
    "integer": (int,),
    "number": (int, float),
    "boolean": (bool,),
    "array": (list,),
    "object": (dict,),
}


class ToolError(Exception):
    """An expected failure that is reported to the MCP client as a tool error."""


class Tool(object):
    def __init__(self, name, description, params, func, main_thread, changes_scene):
        self.name = name
        self.description = description
        self.params = params
        self.func = func
        self.main_thread = main_thread
        self.changes_scene = changes_scene

    def input_schema(self):
        required = [key for key, spec in self.params.items() if spec.get("required")]
        properties = {}
        for key, spec in self.params.items():
            properties[key] = dict((k, v) for k, v in spec.items() if k != "required")
        schema = {"type": "object", "properties": properties, "additionalProperties": False}
        if required:
            schema["required"] = required
        return schema

    def describe(self):
        return {
            "name": self.name,
            "description": self.description,
            "inputSchema": self.input_schema(),
            "annotations": {"readOnlyHint": not self.changes_scene},
        }


def _check_value(name, value, spec):
    kind = spec.get("type")
    allowed = _TYPES.get(kind)
    if allowed is None:
        raise ToolError("Parameter '%s' has an unsupported type in its spec" % name)
    # bool is a subclass of int in Python; do not accept it as a number.
    if isinstance(value, bool) and kind != "boolean":
        raise ToolError("Parameter '%s' must be %s" % (name, kind))
    if not isinstance(value, allowed):
        raise ToolError("Parameter '%s' must be %s" % (name, kind))
    if "enum" in spec and value not in spec["enum"]:
        raise ToolError("Parameter '%s' must be one of: %s" % (name, ", ".join(str(v) for v in spec["enum"])))
    if kind in ("integer", "number"):
        if value != value or value in (float("inf"), float("-inf")):
            raise ToolError("Parameter '%s' must be a finite number" % name)
        if "minimum" in spec and value < spec["minimum"]:
            raise ToolError("Parameter '%s' must be at least %s" % (name, spec["minimum"]))
        if "maximum" in spec and value > spec["maximum"]:
            raise ToolError("Parameter '%s' must be at most %s" % (name, spec["maximum"]))
    if kind == "string":
        if "maxLength" in spec and len(value) > spec["maxLength"]:
            raise ToolError("Parameter '%s' is longer than %d characters" % (name, spec["maxLength"]))
        if "\x00" in value:
            raise ToolError("Parameter '%s' contains a null character" % name)
    if kind == "array":
        if "maxItems" in spec and len(value) > spec["maxItems"]:
            raise ToolError("Parameter '%s' has more than %d items" % (name, spec["maxItems"]))
        if "minItems" in spec and len(value) < spec["minItems"]:
            raise ToolError("Parameter '%s' needs at least %d items" % (name, spec["minItems"]))
        item_spec = spec.get("items")
        if item_spec:
            for index, item in enumerate(value):
                _check_value("%s[%d]" % (name, index), item, item_spec)
    if kind == "object":
        value_spec = spec.get("additionalProperties")
        if isinstance(value_spec, dict):
            if "maxProperties" in spec and len(value) > spec["maxProperties"]:
                raise ToolError("Parameter '%s' has more than %d entries" % (name, spec["maxProperties"]))
            for key, item in value.items():
                _check_value("%s.%s" % (name, key), item, value_spec)


def check_arguments(params, arguments):
    """Return a clean copy of ``arguments`` or raise ToolError."""
    if arguments is None:
        arguments = {}
    if not isinstance(arguments, dict):
        raise ToolError("Tool arguments must be an object")
    unknown = sorted(set(arguments) - set(params))
    if unknown:
        raise ToolError("Unknown parameter(s): %s" % ", ".join(unknown))
    clean = {}
    for name, spec in params.items():
        if name not in arguments or arguments[name] is None:
            if spec.get("required"):
                raise ToolError("Missing required parameter '%s'" % name)
            continue
        _check_value(name, arguments[name], spec)
        clean[name] = arguments[name]
    return clean


class ToolSet(object):
    """A fixed, ordered set of tools."""

    def __init__(self):
        self._tools = {}

    def tool(self, name, description, params=None, main_thread=True, changes_scene=False):
        """Decorator that registers a function as a tool.

        main_thread: run the function on the host application's main thread.
        changes_scene: the tool modifies the open scene or writes a file.
        """
        params = params or {}

        def register(func):
            if name in self._tools:
                raise ValueError("Duplicate tool name: %s" % name)
            self._tools[name] = Tool(name, description, params, func, main_thread, changes_scene)
            return func

        return register

    def get(self, name):
        return self._tools.get(name)

    def names(self):
        return list(self._tools)

    def describe_all(self):
        return [tool.describe() for tool in self._tools.values()]

    def __len__(self):
        return len(self._tools)
