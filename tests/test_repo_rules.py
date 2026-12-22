"""Rules the repository must keep: synced core copies and no dynamic code in a bridge."""

import ast
import os
import subprocess
import sys
import unittest

import _paths

APPS = os.path.join(_paths.ROOT, "apps")
SHARED = os.path.join(_paths.ROOT, "shared")
FORBIDDEN_CALLS = {"eval", "exec", "compile", "__import__", "execfile"}
FORBIDDEN_MODULES = {"subprocess", "ctypes", "pickle", "marshal", "code", "codeop", "runpy", "socketserver"}
FORBIDDEN_ATTRIBUTES = {("os", "system"), ("os", "popen"), ("os", "startfile"), ("os", "execv"), ("os", "spawnv")}


def python_files():
    for base in (APPS, SHARED):
        for folder, _dirs, files in os.walk(base):
            for name in files:
                if name.endswith(".py") and name != "_scratch.py":
                    yield os.path.join(folder, name)


class Rules(unittest.TestCase):
    def test_shared_core_copies_match(self):
        script = os.path.join(_paths.ROOT, "scripts", "sync_shared.py")
        result = subprocess.run([sys.executable, script, "--check"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        self.assertEqual(result.returncode, 0, result.stdout.decode("utf-8", "replace"))

    def test_no_dynamic_code_or_process_launch(self):
        problems = []
        for path in python_files():
            with open(path, encoding="utf-8") as handle:
                tree = ast.parse(handle.read(), path)
            short = os.path.relpath(path, _paths.ROOT)
            for node in ast.walk(tree):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in FORBIDDEN_CALLS:
                    problems.append("%s:%d calls %s()" % (short, node.lineno, node.func.id))
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        if alias.name.split(".")[0] in FORBIDDEN_MODULES:
                            problems.append("%s:%d imports %s" % (short, node.lineno, alias.name))
                if isinstance(node, ast.ImportFrom) and (node.module or "").split(".")[0] in FORBIDDEN_MODULES:
                    problems.append("%s:%d imports from %s" % (short, node.lineno, node.module))
                if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and (node.value.id, node.attr) in FORBIDDEN_ATTRIBUTES:
                    problems.append("%s:%d uses %s.%s" % (short, node.lineno, node.value.id, node.attr))
        self.assertEqual(problems, [])

    def test_no_project_file_or_script_operators(self):
        """No bridge saves or opens the user's project, and none calls Blender's script operators."""
        banned = ("save_mainfile", "save_as_mainfile", "open_mainfile", "read_factory_settings", "read_homefile",
                  "ops.script", "python_file_run", "SaveProject", "LoadProject", "NewProject", "quit_blender")
        for path in python_files():
            with open(path, encoding="utf-8") as handle:
                text = handle.read()
            for word in banned:
                self.assertNotIn(word, text, "%s uses %s" % (os.path.relpath(path, _paths.ROOT), word))

    def test_bind_address_is_not_configurable(self):
        for path in python_files():
            with open(path, encoding="utf-8") as handle:
                text = handle.read()
            self.assertNotIn("0.0.0.0", text, path)


if __name__ == "__main__":
    unittest.main()
