---
name: asset-pipeline
description: Take an asset from Blender into Character Creator or iClone and prove it arrived right - build or fix it in Blender, check scale, rig, skin weights and materials, export it with the matching preset, import it in the Reallusion application and compare its size there. Use when the user wants a prop, a character or a motion moved from Blender to Character Creator or iClone, or asks why an imported asset has the wrong size or broken skinning.
---

# From Blender to Character Creator or iClone

This uses three MCP servers: `nomaddevs-blender` (8768), `nomaddevs-character-creator` (8767) and `nomaddevs-iclone` (8766). Each answers only while its application is open and its bridge is started. Check with a `get_scene_info` call on each one you need before you begin, and ask the user to start what is missing.

No bridge saves a project. The user saves in each application. Ask for an empty export folder outside any project the user cares about.

## Units

Blender works in metres, Reallusion applications in centimetres. The export presets handle the conversion. Your check is the size: a 1.8 m character must measure about 180 cm after import.

## 1. Fix it in Blender

Follow the `blender-assets` skill: read the mesh statistics, then merge doubles, recalculate normals, and decimate if the user gave a triangle budget.

## 2. Check before export

Do not export until each line is answered:

- Scale: `list_objects` gives the size in metres. Write it down. `check_rig` or `get_mesh_stats` shows unapplied scale (`scale_applied` in the mesh statistics). For a static prop use `apply_transforms`. For a rigged model ask the user first.
- Rig (characters and motions): `check_rig` must return no issue you cannot explain to the user: one root bone, no duplicate or empty names, no zero-length bones.
- Skin weights: `check_skin_weights` with `max_influences` 4. Run `clean_skin_weights` if it reports vertices over the limit or weights that do not add up to 1. Unweighted vertices need the user: the bridge cannot paint weights.
- Materials: `list_materials`. Each material should use image textures that exist on disk. If a material is procedural, bake it with `bake_textures` and tell the user the baked maps are not yet connected to the material: the bridge has no tool for that.

## 3. Export

| Asset | Blender tool and preset | Reallusion `import_fbx` kind |
| --- | --- | --- |
| Static prop | `export_fbx` `iclone_prop` | `prop` |
| Rigged character | `export_fbx` `cc_character` | `humanoid` (or `creature`) |
| Motion on an armature | `export_fbx` `iclone_motion` | `humanoid` |

Call the export once without `confirm` to see the plan, then with `confirm: true`.

Only the prop route was verified end to end (Blender 4.4 to iClone 8.70 and Character Creator 4.66). Tell the user when you use one of the other two routes that it is untested, and check the result with extra care.

## 4. Import and verify

1. Warn the user first: the application opens its own Import Settings window, and the tool waits until a person answers it (Convert All). If the call seems to hang, that window is open.
2. Call `import_fbx` on the Character Creator or iClone server with the path and kind. It returns the new objects with `size_cm`.
3. Compare `size_cm` with the Blender size times 100. They should agree within about 1 percent. If the size is off by 100, the wrong preset or unapplied scale is the cause: fix it in Blender and export again to a new file name. Do not scale the object in the Reallusion application to hide it.
4. `get_object_bounds` reads the size again later. In iClone, `list_objects` and `get_transform` confirm the object and its position.
5. For a character in iClone, `list_motion_bones` shows whether the rig was recognised.

## 5. Report

Give the user: the Blender size and the imported size, the triangle count, the issues you fixed with their numbers, what you could not check (how it looks, how it deforms in motion), and the paths of the files you wrote.
