"""Each bridge registers exactly its documented tools, with no code-running tool among them."""

import importlib
import os
import sys
import types
import unittest

import _paths


class _Anything(types.ModuleType):
    """Stand-in for an application's Python API: every attribute exists."""

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        return 0


EXPECTED = {
    ("iclone-plugin", "ic_tools"): [
        "get_scene_info", "list_objects", "select_objects", "get_transform", "set_transform",
        "get_camera", "set_current_camera", "set_camera_lens",
        "get_timeline", "set_frame", "play", "stop",
        "list_clips", "load_motion", "add_clip", "break_clip", "bake_fk_to_ik",
        "list_motion_bones", "get_bone_pose", "set_bone_key", "set_effector_key",
        "list_expressions", "set_expression_key", "render_image",
    ],
    ("cc-plugin", "cc_tools"): [
        "get_scene_info", "list_shaping_categories", "list_shaping_sliders", "set_shaping_slider",
        "list_clothes", "list_hair", "list_accessories", "export_fbx",
    ],
}
SUSPICIOUS = ("python", "exec", "eval", "script", "shell", "command", "run_")
WRITES_FILES = {"render_image", "export_fbx"}


def load_toolset(app, package_name):
    """Import one app's tool package in isolation and collect its tools."""
    from awn_bridge import ToolSet
    folder = os.path.join(_paths.ROOT, "apps", app)
    saved_path, saved_api = list(sys.path), sys.modules.get("RLPy")
    sys.modules["RLPy"] = _Anything("RLPy")
    sys.path.insert(0, folder)
    try:
        package = importlib.import_module(package_name)
        toolset = ToolSet()
        for name in package.MODULES:
            importlib.import_module("%s.%s" % (package_name, name)).register(toolset)
        return toolset
    finally:
        sys.path[:] = saved_path
        for name in [key for key in sys.modules if key == package_name or key.startswith(package_name + ".")]:
            del sys.modules[name]
        if saved_api is None:
            del sys.modules["RLPy"]
        else:
            sys.modules["RLPy"] = saved_api


class Registries(unittest.TestCase):
    def test_tool_lists_are_fixed(self):
        for (app, package_name), expected in EXPECTED.items():
            names = [tool["name"] for tool in load_toolset(app, package_name).describe_all()]
            self.assertEqual(names, expected, app)

    def test_no_tool_name_suggests_running_code(self):
        for (app, package_name) in EXPECTED:
            for tool in load_toolset(app, package_name).describe_all():
                for word in SUSPICIOUS:
                    self.assertNotIn(word, tool["name"], "%s: %s" % (app, tool["name"]))

    def test_file_writing_tools_ask_for_confirm(self):
        for (app, package_name) in EXPECTED:
            for tool in load_toolset(app, package_name).describe_all():
                if tool["name"] in WRITES_FILES:
                    self.assertIn("confirm", tool["inputSchema"]["properties"], tool["name"])


if __name__ == "__main__":
    unittest.main()
