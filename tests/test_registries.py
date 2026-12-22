"""Each bridge registers exactly its documented tools, with no code-running tool among them."""

import importlib
import os
import sys
import types
import unittest

import _paths


class _Meta(type):
    def __getattr__(cls, name):
        if name.startswith("__"):
            raise AttributeError(name)
        return cls


class _Dummy(metaclass=_Meta):
    """Stands in for any class or value of an application's Python API."""

    def __init__(self, *_args, **_kwargs):
        pass


class _Anything(types.ModuleType):
    """Stand-in for an application's Python API: every attribute exists."""

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        return _Dummy


API_MODULES = ("RLPy", "bpy", "bmesh")

EXPECTED = {
    ("iclone-plugin", "ic_tools"): [
        "get_scene_info", "list_objects", "select_objects", "get_transform", "set_transform",
        "get_camera", "set_current_camera", "set_camera_lens",
        "get_timeline", "set_frame", "play", "stop",
        "list_clips", "load_motion", "add_clip", "break_clip", "bake_fk_to_ik",
        "list_motion_bones", "get_bone_pose", "set_bone_key", "set_effector_key",
        "list_expressions", "set_expression_key", "render_image",
        "import_fbx", "get_object_bounds",
    ],
    ("cc-plugin", "cc_tools"): [
        "get_scene_info", "list_shaping_categories", "list_shaping_sliders", "set_shaping_slider",
        "list_clothes", "list_hair", "list_accessories", "export_fbx",
        "import_fbx", "get_object_bounds",
    ],
    ("blender-addon", "nomaddevs_anim_bridge.bl_tools"): [
        "get_scene_info", "list_objects",
        "import_fbx", "import_obj", "export_fbx", "export_obj",
        "get_mesh_stats", "recalculate_normals", "merge_doubles", "decimate", "apply_transforms",
        "check_rig", "check_skin_weights", "clean_skin_weights",
        "list_materials", "bake_textures",
    ],
}
SUSPICIOUS = ("python", "exec", "eval", "script", "shell", "command", "run_")
WRITES_FILES = {"render_image", "export_fbx", "export_obj", "bake_textures"}


def load_toolset(app, package_name):
    """Import one app's tool package in isolation and collect its tools."""
    from nomaddevs_bridge import ToolSet
    folder = os.path.join(_paths.ROOT, "apps", app)
    top = package_name.split(".")[0]
    saved_path = list(sys.path)
    saved_modules = dict((name, sys.modules.get(name)) for name in API_MODULES)
    for name in API_MODULES:
        sys.modules[name] = _Anything(name)
    sys.path.insert(0, folder)
    try:
        package = importlib.import_module(package_name)
        toolset = ToolSet()
        for name in package.MODULES:
            importlib.import_module("%s.%s" % (package_name, name)).register(toolset)
        return toolset
    finally:
        sys.path[:] = saved_path
        for name in [key for key in sys.modules if key == top or key.startswith(top + ".") or key == "rl_assets"]:
            del sys.modules[name]
        for name, module in saved_modules.items():
            if module is None:
                del sys.modules[name]
            else:
                sys.modules[name] = module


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
