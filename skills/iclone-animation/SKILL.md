---
name: iclone-animation
description: Animate a character in iClone 8 through the nomaddevs-iclone MCP server - read the scene, load motions, key motion bones and hand, foot or hip targets, key facial expressions, set cameras and render a frame. Use when the user asks to pose or animate a character in iClone, edit a motion clip, set up a camera, or render from iClone.
---

# iClone animation through the bridge

The tools come from the `nomaddevs-iclone` MCP server (http://127.0.0.1:8766/mcp). It only answers while iClone 8 is open and the bridge is started (Plugins > nomaddevs Anim Bridge > Start). If the tools are missing, ask the user to start it; do not look for another route into iClone.

## Units and conventions

- Frames are timeline frame numbers. `get_timeline` gives the frame rate and range.
- Positions are centimetres in world space. Z is up.
- Rotations are Euler angles in degrees, order XYZ.
- Bone names come from `list_motion_bones`, expression names from `list_expressions`. Never guess a name.

## Always start by reading

1. `get_scene_info`, then `list_objects` (filter by type when the scene is large).
2. `get_timeline`.
3. For character work: `list_clips` for that character. Bone and effector keys need a motion clip under the frame. Where there is none, call `add_clip` first, or `load_motion`.

## Posing

- `set_bone_key` adds an offset on the motion layer of one bone. `rotation` is an offset in degrees on top of the clip's motion, and it is absolute: sending `[0, 20, 0]` twice leaves 20 degrees, not 40. Read the current offset with `get_bone_pose` (`layer_offset`).
- A single layer key holds for the whole clip. To make a move that starts and ends, key the neutral value before and after it.
- `set_effector_key` places a hand, a foot or the hip at a world position. It solves the limb with two-bone IK and keys the three limb bones. Check the answer: `on_target` should be true, and `clamped_to_reach` tells you the point was beyond the limb's reach.
- For a foot, the tool bakes the pose into iClone's IK effectors at that frame. This can settle the other foot too, so read both feet afterwards when the stance matters.
- Move the hip with `set_effector_key` and effector `Hip` before placing hands and feet, because moving the hip moves them.
- After a batch of keys, read the result back with `get_bone_pose` at the keyed frame and at one frame between keys.

## Clips

- `load_motion` puts a motion file (.rlMotion, .iMotion, .iMotionPlus) on a character at a frame. The path must be a file on this computer.
- `break_clip` splits the clip under a frame. `bake_fk_to_ik` writes the current pose into the IK effectors at a frame.

## Face

`set_expression_key` takes a map of expression name to strength (0 to 1) at a frame. Key 0 before and after an expression so it fades in and out.

## Camera and render

- `get_camera` lists the cameras. The built-in Preview Camera refuses lens keys; use a camera the user created.
- `set_camera_lens` keys the focal length; `set_transform` moves a camera like any object; `set_current_camera` switches the view.
- `render_image` writes one frame to an image file. Without `confirm: true` it only reports what it would do. It never overwrites a file. Tell the user the path before you confirm.

## Limits to respect

- The bridge has no tool to save, open or close a project, and none to run scripts. Ask the user to save in iClone.
- Tools that change the scene are marked. Say what you are about to change before a batch of changes, and prefer a copy of the user's project for experiments.
- If a tool reports an error, read the message and fix the call. Do not retry the same call in a loop.
