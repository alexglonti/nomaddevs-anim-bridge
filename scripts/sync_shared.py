"""Copy shared/awn_bridge into every app bridge (or check that the copies match).

Usage:
    python scripts/sync_shared.py          copy
    python scripts/sync_shared.py --check  exit 1 when a copy differs
"""

import filecmp
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE = os.path.join(ROOT, "shared", "awn_bridge")
TARGETS = [
    os.path.join(ROOT, "apps", "iclone-plugin", "awn_bridge"),
    os.path.join(ROOT, "apps", "cc-plugin", "awn_bridge"),
    os.path.join(ROOT, "apps", "blender-addon", "awn_anim_bridge", "awn_bridge"),
]


def source_files():
    return sorted(name for name in os.listdir(SOURCE) if name.endswith(".py"))


def differences(target):
    names = source_files()
    if not os.path.isdir(target):
        return names
    extra = [name for name in os.listdir(target) if name.endswith(".py") and name not in names]
    _same, different, missing = filecmp.cmpfiles(SOURCE, target, names, shallow=False)
    return sorted(different + missing + extra)


def main():
    check_only = "--check" in sys.argv[1:]
    failed = False
    for target in TARGETS:
        if not os.path.isdir(os.path.dirname(target)):
            continue  # that app bridge does not exist yet
        changed = differences(target)
        label = os.path.relpath(target, ROOT)
        if check_only:
            if changed:
                failed = True
                print("OUT OF SYNC %s: %s" % (label, ", ".join(changed)))
            else:
                print("in sync     %s" % label)
            continue
        os.makedirs(target, exist_ok=True)
        for name in os.listdir(target):
            if name.endswith(".py") and name not in source_files():
                os.remove(os.path.join(target, name))
        for name in source_files():
            shutil.copyfile(os.path.join(SOURCE, name), os.path.join(target, name))
        print("copied      %s (%d files)" % (label, len(source_files())))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
