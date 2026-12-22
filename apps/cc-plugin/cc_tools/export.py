"""FBX export of a character."""

import os

import RLPy

from . import rl

TEXTURE_SIZES = {
    "original": "EExportTextureSize_Original",
    "512": "EExportTextureSize_Size_512",
    "1024": "EExportTextureSize_Size_1024",
    "2048": "EExportTextureSize_Size_2048",
    "4096": "EExportTextureSize_Size_4096",
}

# Fixed option sets. "blender" and "unreal"/"unity" differ in the target preset flag only.
PRESETS = ("blender", "unreal", "unity")


def _flags(names):
    value = 0
    for name in names:
        value |= getattr(RLPy, name)
    return value


def _setting(preset, texture_size, embed_textures):
    setting = RLPy.RExportFbxSetting()
    options = ["EExportFbxOptions_AutoSkinRigidMesh", "EExportFbxOptions_RemoveAllUnused"]
    options.append("EExportFbxOptions_EmbedTexture" if embed_textures else "EExportFbxOptions_ExportPbrTextureAsImageInFormatDirectory")
    setting.SetOption(_flags(options))
    options2 = ["EExportFbxOptions2_ResetSelfillumination"]
    if preset == "unreal":
        options2 += ["EExportFbxOptions2_UnrealEngine4BoneAxis", "EExportFbxOptions2_UnrealPreset", "EExportFbxOptions2_RenameDuplicateBoneName", "EExportFbxOptions2_RenameDuplicateMaterialName"]
    elif preset == "unity":
        options2 += ["EExportFbxOptions2_UnityPreset", "EExportFbxOptions2_RenameDuplicateBoneName", "EExportFbxOptions2_RenameDuplicateMaterialName"]
    setting.SetOption2(_flags(options2))
    setting.SetOption3(_flags(["EExportFbxOptions3_ExportJson", "EExportFbxOptions3_ExportVertexColor"]))
    setting.SetTextureFormat(RLPy.EExportTextureFormat_Default)
    setting.SetTextureSize(getattr(RLPy, TEXTURE_SIZES[texture_size]))
    setting.EnableExportMotion(False)
    return setting


def register(tools):
    @tools.tool(
        "export_fbx",
        "Export a character as an FBX file (mesh, skeleton and textures, no motion). 'path' must be an absolute path ending in .fbx "
        "inside an existing folder, and the file must not exist yet. Texture files and a .json description are written next to it. "
        "'preset' is blender (default), unreal or unity. Without confirm=true nothing is written and the answer says what would happen.",
        {
            "path": {"type": "string", "maxLength": 400, "required": True},
            "confirm": {"type": "boolean"},
            "preset": {"type": "string", "enum": list(PRESETS)},
            "texture_size": {"type": "string", "enum": sorted(TEXTURE_SIZES)},
            "embed_textures": {"type": "boolean"},
            "avatar": rl.AVATAR,
        },
        changes_scene=True,
    )
    def export_fbx(args):
        avatar = rl.find_avatar(args.get("avatar"))
        path = os.path.normpath(args["path"])
        if not os.path.isabs(path):
            raise rl.ToolError("'path' must be an absolute path")
        if os.path.splitext(path)[1].lower() != ".fbx":
            raise rl.ToolError("The file name must end in .fbx")
        if not os.path.isdir(os.path.dirname(path)):
            raise rl.ToolError("The folder does not exist: %s" % os.path.dirname(path))
        if os.path.exists(path):
            raise rl.ToolError("The file already exists and will not be overwritten: %s" % path)
        preset = args.get("preset", "blender")
        texture_size = args.get("texture_size", "original")
        embed = bool(args.get("embed_textures", False))
        plan = {"avatar": avatar.GetName(), "path": path, "preset": preset, "texture_size": texture_size, "embed_textures": embed}
        if not args.get("confirm"):
            plan.update(exported=False, note="Nothing was written. Call again with confirm=true to export.")
            return plan
        try:
            licensed = bool(RLPy.RFileIO.CheckExportFbxHasLicense(avatar))
        except Exception:
            licensed = True
        if not licensed:
            raise rl.ToolError("Character Creator reports that this character holds content without an export licence")
        status = RLPy.RFileIO.ExportFbxFile(avatar, path, _setting(preset, texture_size, embed))
        if not os.path.isfile(path):
            rl.ok(status, "export the FBX file")
            raise rl.ToolError("Character Creator reported success but wrote no file at %s" % path)
        plan.update(exported=True, bytes=os.path.getsize(path))
        return plan
