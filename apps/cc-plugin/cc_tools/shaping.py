"""Shaping (morph) sliders of a character."""

from . import rl

SLIDER_ID = {"type": "string", "maxLength": 300}


def _component(avatar):
    component = avatar.GetAvatarShapingComponent()
    if component is None:
        raise rl.ToolError("Character '%s' has no shaping sliders" % avatar.GetName())
    return component


def _categories(component):
    return [str(name) for name in component.GetShapingMorphCatergoryNames() or []]


def _pairs(component, category):
    """(id, display name) for the sliders of one category."""
    ids = [str(value) for value in component.GetShapingMorphIDs(category) or []]
    names = [str(value) for value in component.GetShapingMorphDisplayNames(category) or []]
    names += [""] * (len(ids) - len(names))
    return list(zip(ids, names))


def _range(component, slider_id):
    limits = component.GetShapingMorphMinMax(slider_id)
    try:
        return float(limits[0]), float(limits[1])
    except Exception:
        return None, None


def _describe(component, slider_id, name, category):
    low, high = _range(component, slider_id)
    return {
        "id": slider_id,
        "name": name,
        "category": category,
        "weight": round(float(component.GetShapingMorphWeight(slider_id)), 5),
        "min": low,
        "max": high,
    }


def _index(component, categories=None):
    """Ordered {id: (display name, category)}.

    A parent category also lists the sliders of its children, so each slider is
    filed under the deepest category that holds it.
    """
    index = {}
    for category in sorted(categories or _categories(component), key=lambda name: name.count("/")):
        for slider_id, name in _pairs(component, category):
            index[slider_id] = (name, category)
    return index


def _find(component, slider_id):
    found = _index(component).get(slider_id)
    if found is None:
        raise rl.ToolError("No shaping slider with id '%s'; call list_shaping_sliders for the ids" % slider_id)
    return found


def register(tools):
    @tools.tool(
        "list_shaping_categories",
        "Categories of the character's shaping sliders with the number of sliders in each. Categories form a tree with '/' in the name, and a parent's count includes its children.",
        {"avatar": rl.AVATAR},
    )
    def list_shaping_categories(args):
        avatar = rl.find_avatar(args.get("avatar"))
        component = _component(avatar)
        return {
            "avatar": avatar.GetName(),
            "categories": [{"name": name, "sliders": len(_pairs(component, name))} for name in _categories(component)],
        }

    @tools.tool(
        "list_shaping_sliders",
        "Shaping sliders of a character: id, display name, category, current weight and allowed range. "
        "Filter with 'category' (exact name from list_shaping_categories), 'search' (text in the name or id) "
        "or 'changed_only' (weight not 0). Results come in pages: 'offset' and 'limit' (default 50).",
        {
            "avatar": rl.AVATAR,
            "category": {"type": "string", "maxLength": 200},
            "search": {"type": "string", "maxLength": 100},
            "changed_only": {"type": "boolean"},
            "offset": {"type": "integer", "minimum": 0, "maximum": 100000},
            "limit": {"type": "integer", "minimum": 1, "maximum": 200},
        },
    )
    def list_shaping_sliders(args):
        avatar = rl.find_avatar(args.get("avatar"))
        component = _component(avatar)
        categories = _categories(component)
        if args.get("category"):
            if args["category"] not in categories:
                raise rl.ToolError("No shaping category named '%s'" % args["category"])
            prefix = args["category"] + "/"
            categories = [name for name in categories if name == args["category"] or name.startswith(prefix)]
        needle = (args.get("search") or "").lower()
        matches = []
        for slider_id, (name, category) in _index(component, categories).items():
            if needle and needle not in name.lower() and needle not in slider_id.lower():
                continue
            if args.get("changed_only") and abs(float(component.GetShapingMorphWeight(slider_id))) < 1e-6:
                continue
            matches.append((slider_id, name, category))
        offset = args.get("offset", 0)
        limit = args.get("limit", 50)
        page = matches[offset:offset + limit]
        return {
            "avatar": avatar.GetName(),
            "total": len(matches),
            "offset": offset,
            "returned": len(page),
            "sliders": [_describe(component, slider_id, name, category) for slider_id, name, category in page],
        }

    @tools.tool(
        "set_shaping_slider",
        "Set one shaping slider of a character to a weight inside the slider's own range (see 'min' and 'max' in list_shaping_sliders). "
        "Changes the character's shape.",
        {
            "id": dict(SLIDER_ID, required=True),
            "weight": {"type": "number", "minimum": -1000, "maximum": 1000, "required": True},
            "avatar": rl.AVATAR,
        },
        changes_scene=True,
    )
    def set_shaping_slider(args):
        avatar = rl.find_avatar(args.get("avatar"))
        component = _component(avatar)
        name, category = _find(component, args["id"])
        low, high = _range(component, args["id"])
        weight = float(args["weight"])
        if low is not None and not (min(low, high) - 1e-6 <= weight <= max(low, high) + 1e-6):
            raise rl.ToolError("Weight %s is outside this slider's range %s to %s" % (weight, low, high))
        before = round(float(component.GetShapingMorphWeight(args["id"])), 5)
        rl.ok(component.SetShapingMorphWeight(args["id"], weight), "set the slider")
        info = _describe(component, args["id"], name, category)
        info["avatar"] = avatar.GetName()
        info["weight_before"] = before
        return info
