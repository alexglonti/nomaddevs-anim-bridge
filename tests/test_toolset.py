import unittest

import _paths  # noqa: F401
from nomaddevs_bridge import ToolError, ToolSet
from nomaddevs_bridge.toolset import check_arguments

SPEC = {
    "name": {"type": "string", "maxLength": 8, "required": True},
    "frame": {"type": "integer", "minimum": 0, "maximum": 100},
    "weight": {"type": "number"},
    "confirm": {"type": "boolean"},
    "position": {"type": "array", "items": {"type": "number"}, "minItems": 3, "maxItems": 3},
    "mode": {"type": "string", "enum": ["a", "b"]},
}


class CheckArguments(unittest.TestCase):
    def test_accepts_declared_values(self):
        clean = check_arguments(SPEC, {"name": "hip", "frame": 3, "position": [1, 2.5, 3]})
        self.assertEqual(clean, {"name": "hip", "frame": 3, "position": [1, 2.5, 3]})

    def test_refuses_unknown_parameter(self):
        with self.assertRaises(ToolError):
            check_arguments(SPEC, {"name": "hip", "code": "print(1)"})

    def test_requires_required(self):
        with self.assertRaises(ToolError):
            check_arguments(SPEC, {"frame": 1})

    def test_none_counts_as_missing(self):
        self.assertEqual(check_arguments(SPEC, {"name": "hip", "frame": None}), {"name": "hip"})

    def test_wrong_types(self):
        for bad in ({"name": 5}, {"name": "a", "frame": "1"}, {"name": "a", "frame": 1.5}, {"name": "a", "confirm": 1},
                    {"name": "a", "frame": True}, {"name": "a", "position": "1,2,3"}, {"name": "a", "position": [1, "2", 3]}):
            with self.assertRaises(ToolError, msg=repr(bad)):
                check_arguments(SPEC, bad)

    def test_limits(self):
        for bad in ({"name": "a", "frame": -1}, {"name": "a", "frame": 101}, {"name": "toolongname"},
                    {"name": "a", "position": [1, 2]}, {"name": "a", "position": [1, 2, 3, 4]}, {"name": "a", "mode": "c"},
                    {"name": "a", "weight": float("nan")}, {"name": "a", "weight": float("inf")}, {"name": "a\x00"}):
            with self.assertRaises(ToolError, msg=repr(bad)):
                check_arguments(SPEC, bad)

    def test_arguments_must_be_an_object(self):
        with self.assertRaises(ToolError):
            check_arguments(SPEC, ["hip"])

    def test_object_values_are_checked(self):
        spec = {"weights": {"type": "object", "additionalProperties": {"type": "number", "minimum": 0, "maximum": 1}, "maxProperties": 2}}
        self.assertEqual(check_arguments(spec, {"weights": {"a": 0.5}}), {"weights": {"a": 0.5}})
        for bad in ({"weights": {"a": 2}}, {"weights": {"a": "x"}}, {"weights": {"a": 0, "b": 0, "c": 0}}):
            with self.assertRaises(ToolError, msg=repr(bad)):
                check_arguments(spec, bad)


class Registry(unittest.TestCase):
    def test_register_and_describe(self):
        tools = ToolSet()

        @tools.tool("read_it", "Reads.", {"name": {"type": "string", "required": True}})
        def read_it(args):
            return args

        @tools.tool("change_it", "Changes.", changes_scene=True)
        def change_it(args):
            return args

        self.assertEqual(tools.names(), ["read_it", "change_it"])
        described = {tool["name"]: tool for tool in tools.describe_all()}
        self.assertTrue(described["read_it"]["annotations"]["readOnlyHint"])
        self.assertFalse(described["change_it"]["annotations"]["readOnlyHint"])
        schema = described["read_it"]["inputSchema"]
        self.assertEqual(schema["required"], ["name"])
        self.assertIs(schema["additionalProperties"], False)
        self.assertNotIn("required", schema["properties"]["name"])

    def test_duplicate_name_is_refused(self):
        tools = ToolSet()
        tools.tool("one", "First.")(lambda args: 1)
        with self.assertRaises(ValueError):
            tools.tool("one", "Again.")(lambda args: 2)


if __name__ == "__main__":
    unittest.main()
