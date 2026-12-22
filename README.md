# nomaddevs Anim Bridge

A Claude Code plugin that lets Claude work inside iClone 8, Character Creator and Blender on your own computer. Each application gets a small local MCP server with a fixed list of tools. No tool runs code that arrives in a request.

By Alex Glonti and Viktoria Glonti. MIT licence.

## Status

| Part | Port | State |
| --- | --- | --- |
| iClone 8 plugin (`apps/iclone-plugin`) | 8766 | Working. 26 tools, each checked live in iClone 8.70 |
| Character Creator 4 plugin (`apps/cc-plugin`) | 8767 | Working. 10 tools, each checked live in Character Creator 4.66 |
| Blender add-on (`apps/blender-addon`) | 8768 | Working. 16 tools, each checked live in Blender 4.4 |

A server shows as not connected in Claude Code until its application is open and its bridge is started.

## What the iClone bridge does

Claude can read the open scene, move objects and cameras, load motions onto a character, key motion bones, place hands, feet and the hip with IK, key facial expressions and render a frame to an image file.

Every tool below was called through MCP against iClone 8.70.5009 with a stock character in a new, unsaved project, and its result was read back with a second call.

| Tool | What it does | Changes the scene |
| --- | --- | --- |
| `get_scene_info` | iClone version, project path, frame rate, object counts | no |
| `list_objects` | Characters, props, cameras and lights by name and type | no |
| `select_objects` | Replaces the selection | yes |
| `get_transform` | Position, rotation and scale of an object at a frame | no |
| `set_transform` | Keys position, rotation or scale of an object at a frame | yes |
| `get_camera` | Lens and transform of a camera, list of cameras | no |
| `set_current_camera` | Switches the view to a camera | yes |
| `set_camera_lens` | Keys the focal length of a camera | yes |
| `get_timeline` | Frame rate, range, current frame, playing or not | no |
| `set_frame` | Moves the playhead | yes |
| `play`, `stop` | Starts and stops playback | yes |
| `list_clips` | Motion clips of a character | no |
| `load_motion` | Loads a motion file onto a character at a frame | yes |
| `add_clip` | Adds an empty motion clip so keys can be set there | yes |
| `break_clip` | Splits the clip under a frame | yes |
| `bake_fk_to_ik` | Writes the current pose into the IK effectors at a frame | yes |
| `list_motion_bones` | Names of the character's motion bones | no |
| `get_bone_pose` | Local and world transform of a bone, and its layer offset | no |
| `set_bone_key` | Keys a rotation or position offset on a motion bone | yes |
| `set_effector_key` | Places a hand, a foot or the hip at a world position | yes |
| `list_expressions` | Names of the character's facial expressions | no |
| `set_expression_key` | Keys facial expression strengths at a frame | yes |
| `render_image` | Renders one frame to an image file, only with `confirm: true` | writes a file |
| `import_fbx` | Imports an FBX file as a prop, humanoid, creature or standard character | yes |
| `get_object_bounds` | Size and centre of an object in centimetres | no |

Notes from the live checks:

- `set_effector_key` uses its own two-bone IK and keys the three limb bones, then measures where the bone ended up. Hands, feet and the hip landed within 0.01 cm of reachable targets. For a foot the tool also bakes the pose into iClone's IK effectors at that frame, which can move the other foot slightly.
- `set_camera_lens` works on cameras you create. iClone refuses lens keys on its built-in Preview Camera, and the tool says so.
- `bake_fk_to_ik` returns iClone's success status. Its effect was checked on the feet only.
- The checks used one stock CC character. Other rigs (non-standard or non-human) are untested.
- `import_fbx` was checked with a prop only (a 2 m cube exported from Blender arrived as 200 x 200 x 200 cm). iClone opened its own Import Settings window, and the tool waited until a person pressed Convert All there. The kinds `humanoid`, `creature` and `standard_character` are untested.

## What the Character Creator bridge does

Claude can read the character in the open project, list and set its shaping sliders, list its clothes, hair and accessories, and export it as an FBX file.

Every tool below was called through MCP against Character Creator 4.66.5009 with stock characters in an unsaved project.

| Tool | What it does | Changes the scene |
| --- | --- | --- |
| `get_scene_info` | Character Creator version, project path, characters and their type | no |
| `list_shaping_categories` | The tree of shaping slider categories with slider counts | no |
| `list_shaping_sliders` | Sliders with id, name, category, weight and range; filter by category, search text or changed only | no |
| `set_shaping_slider` | Sets one slider by id, inside its range, and reads the weight back | yes |
| `list_clothes` | Clothes on the character with their layer type | no |
| `list_hair` | Hair parts, brows and beard parts | no |
| `list_accessories` | Accessories on the character | no |
| `export_fbx` | Exports the character as FBX with textures, only with `confirm: true` | writes files |
| `import_fbx` | Imports an FBX file as a prop, humanoid, creature or standard character | yes |
| `get_object_bounds` | Size and centre of an object in centimetres | no |

Notes from the live checks:

- A stock character had more than 1,600 shaping sliders, so `list_shaping_sliders` returns pages. Two sliders can share a display name ("Head Scale" exists twice), so `set_shaping_slider` takes the id.
- `export_fbx` was run with the `blender`, `unreal` and `unity` presets. The files were written and their sizes read back; they were not yet opened in Blender, Unreal or Unity. An export took about 20 seconds and wrote 45 to 200 MB with 512 to 1024 pixel textures.
- The export writes a texture folder and a `.json` file next to the FBX. Give it an empty folder.
- `import_fbx` was checked with a prop only, with the same result and the same Import Settings window as in iClone.
- The export tool asks Character Creator whether the character holds content without an export licence and refuses if so. Only licensed stock content was tested.

## What the Blender bridge does

Claude can import and export FBX and OBJ files, measure and clean meshes, check a rig and its skin weights, and bake textures. The add-on is our own code and has no tool that runs a script.

Every tool below was called through MCP against Blender 4.4.3, started with factory settings, on test meshes made for the purpose.

| Tool | What it does | Changes the scene |
| --- | --- | --- |
| `get_scene_info` | Blender version, file path, unit scale, frame range, object counts | no |
| `list_objects` | Objects with type, size in metres, triangle count, parent and modifiers | no |
| `import_fbx` | Imports an FBX file | yes |
| `import_obj` | Imports an OBJ file, with an optional scale | yes |
| `export_fbx` | Exports to FBX with a preset, only with `confirm: true` | writes a file |
| `export_obj` | Exports to OBJ with a preset, only with `confirm: true` | writes files |
| `get_mesh_stats` | Vertices, triangles, n-gons, loose vertices, non-manifold edges, mergeable vertices, UV maps, shape keys, size | no |
| `recalculate_normals` | Makes the face normals point outward | yes |
| `merge_doubles` | Merges vertices closer than a distance | yes |
| `decimate` | Reduces triangles by a ratio or to a target count | yes |
| `apply_transforms` | Applies location, rotation or scale to the mesh data | yes |
| `check_rig` | Bones, roots, unnamed or duplicate names, unapplied scale, meshes bound to the rig | no |
| `check_skin_weights` | Unweighted vertices, vertices over the influence limit, weights that do not add up to 1 | no |
| `clean_skin_weights` | Limits influences per vertex, removes tiny weights, normalises | yes |
| `list_materials` | Materials with their textures and the objects that use them | no |
| `bake_textures` | Bakes base colour, normal, roughness, AO or emission maps to PNG, only with `confirm: true` | writes files |

Export presets: `export_fbx` has `plain`, `cc_character`, `iclone_prop` and `iclone_motion`; `export_obj` has `plain` and `reallusion` (centimetres).

Notes from the live checks:

- A 2 m cube exported with the `iclone_prop` preset arrived in iClone 8.70 and in Character Creator 4.66 at 200 x 200 x 200 cm. The presets `cc_character` and `iclone_motion` wrote files that Blender reads back, but those files were not yet loaded in Character Creator or iClone.
- `decimate` took a 3,968 triangle mesh to 992 by ratio and to 300 by target. `clean_skin_weights` took 144 unnormalised vertices to 0.
- `bake_textures` uses Cycles on the CPU with few samples, then puts the render engine and the material nodes back. It was checked on small meshes at 256 to 1024 pixels, also from a high mesh to a low one. The base colour of metallic materials was not checked.
- Blender 4.2 is the lowest version the add-on declares. Only 4.4.3 was tested.

## Safety

- Each bridge listens on 127.0.0.1 only.
- A request with an `Origin` header is refused, so web pages cannot reach the bridge. No CORS headers are sent.
- The tools are fixed and their arguments are checked. There is no tool that runs Python, scripts or shell commands.
- No tool saves, opens or closes a project. Rendering, exporting and baking need `confirm: true` and never overwrite a file.
- Any program running under your account on the same computer can call a running bridge. Press Stop when you are done.

Details and how to report a problem: [SECURITY.md](SECURITY.md).

Work on a copy of any project you care about. An assistant with these tools can change a lot of keys quickly, and the bridge cannot undo them for you.

## Install

You need Windows, Claude Code, and at least one of iClone 8, Character Creator 4 and Blender 4.2 or newer. The plugins use the applications' own Python and install nothing else.

### 1. The iClone plugin

To try it once, without installing: in iClone choose Script > Load Python and pick `apps/iclone-plugin/main.py` from your copy of this repository.

To have it in the Plugins menu every time: copy the folder `apps/iclone-plugin` into iClone's `Bin64\OpenPlugin` folder (for a default install that is under `C:\Program Files\Reallusion\iClone 8`), rename the copy to `nomaddevs Anim Bridge`, and restart iClone. Windows will ask for administrator permission for the copy.

Then open Plugins > nomaddevs Anim Bridge > Open the bridge window and press Start. The window shows the address, http://127.0.0.1:8766/mcp. If another plugin already uses port 8766, stop that one first.

### 2. The Character Creator plugin

It works the same way. To try it once: in Character Creator choose Script > Load Python and pick `apps/cc-plugin/main.py`. To keep it: copy the folder `apps/cc-plugin` into Character Creator's `Bin64\OpenPlugin` folder, rename the copy to `nomaddevs Anim Bridge`, and restart Character Creator. Its address is http://127.0.0.1:8767/mcp.

### 3. The Blender add-on

Make a zip file of the folder `apps/blender-addon/nomaddevs_anim_bridge`. In Blender choose Edit > Preferences > Add-ons, open the arrow menu at the top right, choose Install from Disk and pick the zip file. Then open the sidebar of the 3D viewport (press N), choose the tab "nomaddevs" and press Start. The address is http://127.0.0.1:8768/mcp.

We tested the add-on by registering it from the repository folder. Installing it from a zip file was not checked yet.

### 4. The Claude Code plugin

In Claude Code:

```
/plugin marketplace add alexglonti/nomaddevs-anim-bridge
/plugin install nomaddevs-anim-bridge@nomaddevs-anim-bridge
```

This adds the three MCP servers and the skills. Start the application and its bridge before you start Claude Code, or reconnect the server (`nomaddevs-iclone`, `nomaddevs-character-creator` or `nomaddevs-blender`) from `/mcp` afterwards.

Without the plugin you can add the servers alone:

```
claude mcp add --transport http nomaddevs-iclone http://127.0.0.1:8766/mcp
claude mcp add --transport http nomaddevs-character-creator http://127.0.0.1:8767/mcp
claude mcp add --transport http nomaddevs-blender http://127.0.0.1:8768/mcp
```

## Test

The unit tests need Python 3.8 or newer and no application:

```
python -m unittest discover -s tests
```

To check a running bridge by hand:

```
curl http://127.0.0.1:8766/health
curl -H "Content-Type: application/json" -d "{\"jsonrpc\":\"2.0\",\"id\":1,\"method\":\"tools/list\"}" http://127.0.0.1:8766/mcp
curl -i -H "Origin: https://example.com" http://127.0.0.1:8766/health
```

The last call must answer 403. Use port 8767 for the Character Creator bridge and 8768 for Blender.

## Contribute

Read [CONTRIBUTING.md](CONTRIBUTING.md) first. The short version: original code only, no tool that runs code from a request, and every tool is checked live in a new, unsaved project before it is listed here.

## Licence

MIT, see [LICENSE](LICENSE). The Blender add-on uses Blender's Python API, which is under the GNU GPL. MIT is compatible with it, and the GPL applies to the add-on when it is distributed together with Blender. iClone and Character Creator are products of Reallusion, and Blender is a project of the Blender Foundation. This project is not affiliated with either.
