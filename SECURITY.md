# Security

## What the bridges do to stay safe

Each bridge is a small HTTP server inside the host application (iClone, Character Creator or Blender). All of them follow the same rules, and the code for these rules is shared (`shared/nomaddevs_bridge`).

- The server listens on 127.0.0.1 only. The address is a constant in the code and cannot be changed by a setting.
- Any request with an `Origin` header gets 403. Browsers add that header to cross-site requests, so a web page you visit cannot drive the bridge.
- The `Host` header must be `127.0.0.1` or `localhost` on the bridge port. This blocks DNS rebinding.
- No CORS header is ever sent, and `OPTIONS` (preflight) gets 403.
- Only `GET /health` and `POST /mcp` exist. `POST` needs `Content-Type: application/json`, and bodies over 1 MB are refused.
- The tool list is fixed in the code. No tool runs Python, a script or a shell command that arrives in a request, and none will be accepted into this project.
- Tool arguments are checked against a declared type, range and length before the tool runs. Unknown arguments are refused.
- No tool saves, opens or closes a project. Tools that write a file (a render, an export, a texture bake) need `confirm: true`, take an absolute path with an allowed extension, and never overwrite.
- The server runs only after you press Start in the bridge window (in Blender, the sidebar panel), and Stop ends it. Two environment variables change this, and both are off unless you set them yourself before starting the application: `NOMADDEVS_BRIDGE_AUTOSTART=1` starts the server when the plugin loads, and `NOMADDEVS_BRIDGE_DEV=1` makes the plugin reload its own tool files from its own folder when they change on disk (for development).

`tests/test_httpd.py` and `tests/test_repo_rules.py` check these rules on every run.

## What this does not protect against

- Any program running under your user account on the same computer can call the bridge. There is no password. Do not start a bridge on a computer where you do not trust the local software.
- The bridge gives an AI assistant real control of the open scene. Work on a copy of a project you care about, and save before a long session.

## Reporting a vulnerability

Please do not open a public issue for a security problem. Use GitHub's private reporting instead: on the repository page open Security > Report a vulnerability. Describe the steps and the affected app bridge. We will answer there.
