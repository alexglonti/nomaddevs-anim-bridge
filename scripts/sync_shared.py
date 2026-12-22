"""Copy the shared code into every app bridge (or check that the copies match).

Usage:
    python scripts/sync_shared.py          copy
    python scripts/sync_shared.py --check  exit 1 when a copy differs

Each application loads its plugin from one self-contained folder, so the
shared code is copied in rather than imported from outside.
"""

import filecmp
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# (source folder, target folder, True when the target holds only these files)
COPIES = [
    ("shared/nomaddevs_bridge", "apps/iclone-plugin/nomaddevs_bridge", True),
    ("shared/nomaddevs_bridge", "apps/cc-plugin/nomaddevs_bridge", True),
    ("shared/nomaddevs_bridge", "apps/blender-addon/nomaddevs_anim_bridge/nomaddevs_bridge", True),
    ("shared/reallusion", "apps/iclone-plugin", False),
    ("shared/reallusion", "apps/cc-plugin", False),
]


def full(path):
    return os.path.join(ROOT, *path.split("/"))


def source_files(source):
    return sorted(name for name in os.listdir(source) if name.endswith(".py"))


def differences(source, target, owns_folder):
    names = source_files(source)
    if not os.path.isdir(target):
        return names
    extra = []
    if owns_folder:
        extra = [name for name in os.listdir(target) if name.endswith(".py") and name not in names]
    _same, different, missing = filecmp.cmpfiles(source, target, names, shallow=False)
    return sorted(different + missing + extra)


def app_exists(target):
    """An app bridge counts as present once its folder under apps/ exists."""
    relative = os.path.relpath(target, os.path.join(ROOT, "apps"))
    return os.path.isdir(os.path.join(ROOT, "apps", relative.split(os.sep)[0]))


def main():
    check_only = "--check" in sys.argv[1:]
    failed = False
    for source_name, target_name, owns_folder in COPIES:
        source, target = full(source_name), full(target_name)
        if not app_exists(target):
            continue  # that app bridge does not exist yet
        changed = differences(source, target, owns_folder)
        label = "%s -> %s" % (source_name, target_name)
        if check_only:
            if changed:
                failed = True
                print("OUT OF SYNC %s: %s" % (label, ", ".join(changed)))
            else:
                print("in sync     %s" % label)
            continue
        os.makedirs(target, exist_ok=True)
        if owns_folder:
            for name in os.listdir(target):
                if name.endswith(".py") and name not in source_files(source):
                    os.remove(os.path.join(target, name))
        for name in source_files(source):
            shutil.copyfile(os.path.join(source, name), os.path.join(target, name))
        print("copied      %s (%d files)" % (label, len(source_files(source))))
    if failed:
        print("Run: python scripts/sync_shared.py")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
