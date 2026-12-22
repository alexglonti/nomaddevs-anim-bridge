---
name: blender-assets
description: Prepare and check 3D assets in Blender through the nomaddevs-blender MCP server - import and export FBX and OBJ, read mesh statistics, fix normals, merge double vertices, decimate, apply transforms, check a rig and its skin weights, list materials and bake textures. Use when the user asks to clean, reduce, check, bake or export a mesh or a rigged model in Blender, also for Character Creator or iClone.
---

# Blender assets through the bridge

The tools come from the `nomaddevs-blender` MCP server (http://127.0.0.1:8768/mcp). It answers only while Blender is open and the bridge is started (3D viewport sidebar, tab "nomaddevs", Start). If the tools are missing, ask the user to start it. The bridge has no tool that runs a script, and you must not look for one.

The bridge cannot save or open a .blend file. Everything you change stays unsaved until the user saves. Tell the user to work on a copy, and say at the end what you changed.

All mesh tools need Object Mode. If a tool says the object is in another mode, ask the user to press Tab.

## Read first

1. `get_scene_info`, then `list_objects`: names, types, sizes in metres, triangle counts.
2. `get_mesh_stats` on each mesh you will touch. Note `mergeable_vertices`, `non_manifold_edges`, `zero_area_faces`, `ngons`, `loose_vertices`, `shape_keys`, `scale_applied`, the UV maps and the size. It does not count flipped normals; `recalculate_normals` reports how many faces it flipped.
3. For a rigged model: `check_rig` on the armature and `check_skin_weights` on each skinned mesh. Both return an `issues` list in plain words.
4. `list_materials` before any bake or export.

## Clean a mesh

Use this order, and read `get_mesh_stats` again after each step:

1. `merge_doubles` (default distance 0.0001 m). The result gives the vertex count before and after. A larger distance can weld parts that should stay apart, so raise it only when the user agrees.
2. `recalculate_normals`. The result gives the number of faces it flipped.
3. `apply_transforms` when rotation or scale is not neutral. Do not apply transforms on a skinned mesh or its armature without asking: it changes how the rig exports.
4. `decimate` with `ratio` or `target_triangles`, never both. It applies a Decimate modifier before the other modifiers. Skin weights survive, shape keys do not: the tool refuses a mesh with shape keys.

## Skin weights

`check_skin_weights` reports unweighted vertices, vertices with more than `max_influences` bones (default 4), and vertices whose weights do not add up to 1. `clean_skin_weights` limits the influences, removes weights under `min_weight` and normalises. It cannot invent weights: unweighted vertices stay unweighted, so report them to the user.

## Bake textures

`bake_textures` needs `object`, `maps` (any of `base_color`, `normal`, `roughness`, `ao`, `emission`), an absolute `folder` and `confirm: true`. The object needs a UV map without overlaps. Optional: `size` (256 to 4096), `samples`, `margin`, and `source` to bake from a high mesh onto this one (`cage_extrusion` sets the search distance).

- Call it once without `confirm` to see the files it would write. It never overwrites a file.
- It bakes with Cycles on the CPU and puts the render settings back. Start with 1024 or less; large maps take minutes and the call waits.
- The base colour of a metallic material was not verified. Look at the picture before you tell the user it is right.

## Export

`export_fbx` and `export_obj` need an absolute `path`, a `preset` and `confirm: true`, and never overwrite. Name the objects in `objects`; `include_children` adds the meshes parented to an armature.

| Preset | For |
| --- | --- |
| `export_fbx` `plain` | Blender's own defaults |
| `export_fbx` `iclone_prop` | A static prop for iClone or Character Creator (checked: a 2 m cube arrived at 200 cm) |
| `export_fbx` `cc_character` | A rigged character for Character Creator (file written and read back in Blender; not yet loaded in Character Creator) |
| `export_fbx` `iclone_motion` | An armature with its current action (same state: not yet loaded in iClone) |
| `export_obj` `reallusion` | OBJ in centimetres for Reallusion applications |

After any export, import the file again into the scene (`import_fbx`, or `import_obj` with `scale` 0.01 for a centimetre file) only if the user wants proof, because it adds objects. Otherwise report the path and file size the tool returned.

## Report honestly

Give the numbers before and after (triangles, vertices, issues). Say which steps you could not check by looking, such as how a bake looks or how a decimated mesh shades.
