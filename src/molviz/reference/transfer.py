"""Resolve user-selected appearance channels without fitting a molecule to a picture."""

import math
from statistics import mean

from .analysis import brightness, channels, color_hex, mix, paper

ROLES = {
    "palette": ("palette", "accents"),
    "material": ("highlight", "detail"),
    "lighting": ("light_balance", "contrast", "highlight"),
    "background": ("background", "background_top", "variation"),
    "framing": ("span", "silhouette_aspect", "coverage"),
    "representation": ("interior", "mask", "detail"),
    "depth": ("contrast", "detail"),
}
LOCAL = {"palette", "material", "representation"}


def assignment(item):
    """A chain assignment affects its own material/representation, never the entire scene."""
    if not isinstance(item, dict):
        raise ValueError("Choose a valid reference.")
    target = item.get("target_chain")
    if target is not None and (not isinstance(target, str) or not 1 <= len(target) <= 128
                               or not target.isprintable()):
        raise ValueError("Choose a chain in the selected input.")
    roles = item.get("roles", [k for k in ROLES if not target or k in LOCAL])
    if (not isinstance(roles, list) or not 1 <= len(roles) <= len(ROLES)
            or not all(isinstance(k, str) and k in ROLES for k in roles) or len(set(roles)) != len(roles)):
        raise ValueError("Choose one or more different reference roles.")
    if target and set(roles) - LOCAL:
        raise ValueError("Use a whole-scene reference for background, lighting, depth or framing.")
    return dict(roles=roles, target_chain=target)


def measurements(item):
    """Whitelist measurements by channel. Never send unselected metadata or fingerprints."""
    intent = assignment(item)
    keys = {k for role in intent["roles"] for k in ROLES[role]}
    profile = {k: v for k, v in item["profile"].items() if k in keys}
    mask = item["profile"].get("mask")
    if mask in {"swatch", "ambiguous"}:
        profile.pop("coverage", None)
    if mask == "ambiguous" or (mask == "swatch" and "palette" in intent["roles"]):
        # A swatch cannot describe both pigment and paper. An ambiguous image
        # supplies no reliable background. Allow a separate canvas sample.
        for key in ROLES["background"]:
            profile.pop(key, None)
    return dict(profile, **intent)


def _pool(profiles, channel, target=None):
    return [p for p in profiles if channel in p["roles"] and p["target_chain"] == target]


def _mean_color(colors, default):
    return color_hex(mean(ch) for ch in zip(*(channels(c) for c in colors))) if colors else default


def _scalar(sources, key, default):
    values = [p[key] for p in sources if key in p]
    return round(mean(values), 4) if values else default


def _colors(sources, key):
    # Interleave ranks so a small second image gets the same opportunity as a large first one.
    colors = []
    for rank in range(5):
        for p in sources:
            choices = p.get(key, ())
            if rank < len(choices) and all(math.dist(channels(c), channels(choices[rank])) > 32 for c in colors):
                colors.append(choices[rank])
    return colors[:8]


def _surface(profiles, target=None):
    result = {}
    palette = _pool(profiles, "palette", target)
    materials = _pool(profiles, "material", target)
    forms = _pool(profiles, "representation", target)
    if palette:
        result["palette"] = _colors(palette, "palette")
        result["accents"] = _colors(palette, "accents")
    if materials:
        shine = _scalar(materials, "highlight", .34)
        result.update(roughness=round(.58 - .39 * shine, 3),
                      grain=round(min(.45, .85 * _scalar(materials, "detail", 0)), 3))
    if forms:
        # Use the subject interior as a weak hint. Flat swatches supply no geometry cue.
        interior = [p["interior"] for p in forms if "interior" in p]
        if interior:
            result["form"] = "surface" if mean(interior) > .5 else "ribbon"
            # Geometry follows the shape channel only. Ignore flat samples and
            # ribbon edges, which can register as fine surface detail.
            solids = [p for p in forms if p.get("interior", 0) > .5]
            detail = _scalar(solids, "detail", 0.)
            result["relief"] = round(min(1., max(0., (detail - .1) / .3)), 3)
    return result


def resolve(items):
    profiles = [measurements(item) for item in items]
    scene = dict(palette=["#439A99", "#D59062", "#827DB4", "#8DA768"], accents=["#DA7840"],
                 roughness=.38, grain=0., form="ribbon")
    scene.update(_surface(profiles))
    background = _pool(profiles, "background")
    lights = _pool(profiles, "lighting")
    framing = [p for p in _pool(profiles, "framing") if "span" in p]
    for name, default in (("background", "#E9EFF3"), ("background_top", "#FCFCF9")):
        color = _mean_color([p[name] for p in background if name in p], default)
        scene[name] = paper(color) if brightness(channels(color)) < 110 else color
    scene["variation"] = _scalar(background, "variation", 0)
    scene["light_balance"] = _scalar(lights, "light_balance", -.35)
    scene["contrast"] = _scalar(lights, "contrast", .52)
    scene["brilliance"] = _scalar(lights, "highlight", .28)
    # Relief deepens contact shadows. Only a whole-scene light sample can soften
    # that response. A chain-specific sample must not relight other chains.
    if lights and scene.get("relief"):
        scene["softness"] = min(1., max(0., 2 - 4 * scene["brilliance"]))
    scene["depth"] = _scalar(_pool(profiles, "depth"), "contrast", 0)
    scene["framing"] = None
    if framing:
        scene["framing"] = dict(aspect=_scalar(framing, "silhouette_aspect", 1),
                                fill=round(min(.93, max(.5, mean(max(p["span"]) for p in framing))), 4))
    scene["chains"] = {p["target_chain"]: _surface(profiles, p["target_chain"])
                       for p in profiles if p["target_chain"]}
    return scene


def readable(color, background):
    """Keep pale swatches legible on a light canvas."""
    diff = abs(brightness(channels(color)) - brightness(channels(background)))
    if diff < 35 and brightness(channels(color)) > 165:
        return mix(color, "#23384D", .24 * (1 - diff / 35))
    return color
