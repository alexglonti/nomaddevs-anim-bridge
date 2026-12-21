"""Put the shared core and the app folders on sys.path for the tests."""

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for folder in (os.path.join(ROOT, "shared"), os.path.join(ROOT, "apps", "iclone-plugin")):
    if folder not in sys.path:
        sys.path.insert(0, folder)
