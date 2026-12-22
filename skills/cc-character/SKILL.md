---
name: cc-character
description: Work on a character in Character Creator 4 through the nomaddevs-character-creator MCP server - read the character, find and set shaping (morph) sliders, list its clothes, hair and accessories, and export it as FBX for Blender, Unreal or Unity. Use when the user asks to reshape a Character Creator character, check what it wears, or export it.
---

# Character Creator through the bridge

The tools come from the `nomaddevs-character-creator` MCP server (http://127.0.0.1:8767/mcp). It only answers while Character Creator 4 is open and the bridge is started (Plugins > nomaddevs Anim Bridge > Start). If the tools are missing, ask the user to start it; do not look for another route into Character Creator.

The bridge cannot load, save or create a character. The user opens the character; you change and export it. Tell the user to save under a new name if they want to keep your changes.

## Always start by reading

1. `get_scene_info` gives the characters in the project. With one character you can leave out `avatar` in every other call.
2. `list_shaping_sliders` with `changed_only: true` shows what makes this character different from the base. Note these values before you change anything, so you can put them back.

## Shaping sliders

- A character has well over a thousand sliders. Never list them all. Use `list_shaping_categories` to see the tree (names look like `Actor/Body/Leg/Thigh`, and a parent's count includes its children), then `list_shaping_sliders` with a `category`, or with `search` for a word such as "nose" or "shoulder". Results come in pages (`offset`, `limit`).
- `set_shaping_slider` needs the slider `id`, not its name. Two sliders can share a name.
- Each slider has its own range (`min`, `max`); many run from -1 to 1, some from 0 to 1. A weight outside the range is refused.
- The answer carries `weight_before` and the weight read back after the change. Report both to the user.
- Change a few sliders, then ask the user to look. You cannot see the viewport, and small numbers can change a face a lot. Steps of 0.1 to 0.3 are a sensible start.
- Sliders named after a character (for example "CC4 Kevin_Head") hold the whole look of that character. Lowering one fades the character toward the neutral base; do that only when asked.

## Clothes, hair, accessories

`list_clothes`, `list_hair` and `list_accessories` are read-only. Clothes report a layer type (for example Upper, Lower, Shoes). `list_hair` splits scalp hair parts from brows and beard parts. The bridge cannot add or remove items; the user does that from the Content panel.

## FBX export

1. Agree on the target: `preset` is `blender` (default), `unreal` or `unity`.
2. Ask for, or propose, an empty folder. The export writes the `.fbx`, a `.json` description and a texture folder next to it, and a clothed character is 50 to 200 MB.
3. Call `export_fbx` without `confirm` first. It checks the path and reports what it would write.
4. Show that plan to the user, then call again with `confirm: true`. It takes about 20 seconds and Character Creator is busy meanwhile.
5. Report the path and size from the answer.

Options: `texture_size` (`original`, `512`, `1024`, `2048`, `4096`) and `embed_textures` (textures inside the FBX instead of a folder). The export carries mesh, skeleton and textures, no motion. It never overwrites a file, and it refuses a character that holds content without an export licence.

## Limits

- No tool saves, opens or closes a project.
- The tools were checked with standard CC3+ stock characters. Other character types may list fewer sliders or none.
