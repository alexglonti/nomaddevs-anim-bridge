# Contributing

Thanks for wanting to help. This project is small on purpose, so a few rules keep it that way.

## Rules for every change

1. Original code only. Do not copy code from other plugins or add-ons, whatever their licence says. Reallusion's and Blender's official API documentation are the references.
2. No tool that runs code, scripts or shell commands taken from a request. A pull request that adds one will be closed.
3. A tool does one fixed thing. Declare every argument with a type and limits; the core refuses anything else.
4. Every call into the host application runs on its main thread. In the iClone and Character Creator plugins that means the tool keeps the default `main_thread=True`.
5. Tools that change the scene set `changes_scene=True`. Tools that write files need a `confirm` argument, an absolute path, an allowed extension, and must not overwrite.
6. No tool saves, opens or closes the user's project.
7. Standard library only. The plugins run inside the applications' own Python (3.8 in iClone 8), so no third-party packages and no syntax newer than Python 3.8 in `shared/` and the Reallusion plugins.
8. No secrets, e-mail addresses or personal file paths in code, tests, docs or commit messages.

## Layout

- `shared/awn_bridge` is the core (tool registry, MCP messages, HTTP server). Edit it there, then run `python scripts/sync_shared.py` to copy it into each app folder. The copies exist because each application loads its plugin from one self-contained folder.
- `apps/iclone-plugin/ic_tools` holds the iClone tools, one file per area. `ikmath.py` is pure Python and has unit tests.
- `skills/` holds the Claude Code skills that teach the assistant how to use the tools.

## Tests

```
python -m unittest discover -s tests
```

The tests need no application. They cover argument checking, the MCP messages, the HTTP safety rules, the IK maths, the synced copies and a scan for forbidden calls. Add tests for any maths or protocol change.

A tool also needs a live check, because the applications' APIs do not always behave as documented:

1. Open the application with a new, unsaved project and a stock character. Never test on a project you want to keep.
2. Start the bridge and call the tool through MCP.
3. Read the result back with a second tool (for example `get_bone_pose` after `set_bone_key`).
4. Add the tool to the table in the README with the application version you tested.

For faster work on the iClone tools, start iClone with the environment variable `AWN_BRIDGE_DEV=1`. The bridge then reloads its own tool files when they change on disk.

## Pull requests

Keep one topic per pull request, describe how you tested it live, and say which application version you used.
