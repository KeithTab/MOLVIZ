"""Read-only camera inspection and bounded edits of verified local versions."""

import re

from ..execution.runner import query_scene
from .archive import checked, previous
from .inputs import number, options


def crop_box(resolution, point, edge=512):
    """Clamp at the image boundary without shifting the camera or upscaling pixels."""
    width, height = resolution
    w, h = min(width, edge), min(height, edge)
    x, y = point
    return [min(width - w, max(0, round(x * width - w / 2))),
            min(height - h, max(0, round(y * height - h / 2))), w, h]


def inspect_scene(folder, version, executable, point, *, detail=False, seconds=90):
    if (not isinstance(point, list) or len(point) != 2 or not all(number(v, 0, 1) for v in point)):
        raise ValueError("Select a point inside the preview.")
    state, selected, base = previous(folder, version)
    data = checked(base.parent, ".coordinates.json", state["input"]["data_sha256"])
    opts = options(state["settings"])
    settings = dict(device=opts["device"], samples=min(8, opts["samples"]), camera=opts["camera"],
                    resolution=opts["resolution"] if detail else selected["details"]["resolution"], point=point)
    if detail:
        settings["border"] = crop_box(opts["resolution"], point)
    result = query_scene(executable, data, base / "scene.blend", settings, seconds=seconds)
    if detail:
        return settings["border"], result
    if result.get("kind") == "background":
        from PIL import Image
        with Image.open(base / "render.png", formats=("PNG",)) as image:
            xy = tuple(min(n - 1, int(n * v)) for n, v in zip(image.size, point))
            pixel = image.convert("RGB").getpixel(xy)
            result["color"] = "#" + bytes(pixel).hex().upper()
    return result


def adjustment(change):
    """The UI supplies data only. Never accept a script, expressions or arbitrary attributes."""
    if not isinstance(change, dict):
        raise ValueError("Pick a preview material or background first.")
    color, scope = change.get("color"), change.get("scope")
    if not isinstance(color, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
        raise ValueError("Choose a six-digit sRGB color.")
    if scope == "background":
        return f"# Change the camera background\nrecolor(None, 0, {color!r})\n"
    name, slot, rough = (change.get(k) for k in ("name", "slot", "roughness"))
    if scope == "parts":
        from ..execution.parts import KINDS
        part, chain = change.get("part"), change.get("chain")
        if (part not in KINDS or not isinstance(chain, str) or not 1 <= len(chain) <= 128
                or not chain.isprintable() or (rough is not None and not number(rough, 0, 1))):
            raise ValueError("Choose a valid chain and component.")
        return (f"# Update matching {part} components · {color}\n"
                f"if not recolor_parts({color!r}, {part!r}, chain={chain!r}, roughness={rough!r}):\n"
                "    raise ValueError('This selection has no matching components.')\n")
    if (scope not in ("material", "object") or not isinstance(name, str) or not 1 <= len(name) <= 256
            or not name.isprintable() or type(slot) is not int or not 0 <= slot < 32768
            or (rough is not None and not number(rough, 0, 1))):
        raise ValueError("Select a valid object or material slot and a roughness between 0 and 1.")
    return (f"# Update selected {scope} · {color}\n"
            f"recolor({name!r}, {slot}, {color!r}, {rough!r}, whole_object={scope == 'object'})\n")
