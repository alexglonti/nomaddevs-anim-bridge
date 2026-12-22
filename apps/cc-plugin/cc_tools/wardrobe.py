"""What the character wears: clothes, hair and accessories."""

import RLPy

from . import rl


def _each(getter):
    try:
        return list(getter() or [])
    except Exception:
        return []


def register(tools):
    @tools.tool(
        "list_clothes",
        "Clothes on a character: name and type (Upper, Lower, Shoes, Gloves, Accessory or Unknown).",
        {"avatar": rl.AVATAR},
    )
    def list_clothes(args):
        avatar = rl.find_avatar(args.get("avatar"))
        clothes = []
        for cloth in _each(avatar.GetClothes):
            clothes.append({"name": cloth.GetName(), "type": rl.label(cloth.GetClotheType(), "EClotheType_")})
        return {"avatar": avatar.GetName(), "count": len(clothes), "clothes": clothes}

    @tools.tool(
        "list_hair",
        "Hair on a character: name and hair type (Hair_Top, Hair_Base, Hair_Rear, Hair_Bangs, Hair_Accessory or UNKNOWN), "
        "plus facial hair parts such as eyebrows and beards.",
        {"avatar": rl.AVATAR},
    )
    def list_hair(args):
        avatar = rl.find_avatar(args.get("avatar"))
        hair = []
        for item in _each(avatar.GetHairs):
            hair.append({"name": item.GetName(), "type": rl.label(item.GetHairType(), "EHairType_")})
        face_hair = []
        for part in _each(avatar.GetAvatarParts):
            try:
                kind = part.GetFaceHairType()
            except Exception:
                continue
            if kind != RLPy.EFaceHairType_NOT_FACEHAIR:
                face_hair.append({"name": part.GetName(), "type": rl.label(kind, "EFaceHairType_")})
        return {"avatar": avatar.GetName(), "hair": hair, "facial_hair": face_hair}

    @tools.tool(
        "list_accessories",
        "Accessories attached to a character, by name.",
        {"avatar": rl.AVATAR},
    )
    def list_accessories(args):
        avatar = rl.find_avatar(args.get("avatar"))
        names = [item.GetName() for item in _each(avatar.GetAccessories)]
        return {"avatar": avatar.GetName(), "count": len(names), "accessories": names}
