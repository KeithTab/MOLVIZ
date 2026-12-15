"""Continuous transfer from image measurements to editable scene parameters."""

from copy import deepcopy
import math

if __package__.startswith("molviz."):
    from ..composition.contract import material_graph
    from ..config import Recipe, resolved
else:
    from composition.contract import material_graph
    from config import Recipe, resolved
from .reference import channels, color_hex, mix, paper


def replace_graph(design, graph):
    for index, item in enumerate(design["materials"]):
        if item["id"] == graph["id"]:
            design["materials"][index] = graph
            return
    design["materials"].append(graph)


def subject_graph(design):
    name = design["bindings"].get("subject")
    return next((g for g in design["materials"] if g["id"] == name), None)


def transfer(recipe, reference, strength):
    if not .01 <= strength <= 1 or isinstance(strength, bool):
        raise ValueError("Reference strength must be between 0.01 and 1.")
    d, stage, rep = recipe["design"], recipe["stage"], recipe["represent"]
    profile = reference.profile
    d["reference"] = dict(profile, strength=strength)
    recipe["provenance"].update(verified=None, confidence="low", license="Unspecified")
    palette = profile["palette"]
    contrast, highlight = profile["contrast"], profile["highlight"]

    def lerp(a, b):
        return round(resolved(a) + strength * (b - resolved(a)), 4)

    # Convert the two measured border bands separately, with a floor on paper
    # brightness. Standard keeps camera-facing background values in sRGB.
    if strength >= .5:
        recipe["render"]["view_transform"] = "Standard"
    for key in ("background_top", "background"):
        stage[key] = mix(stage.get(key, stage["background"]), paper(profile[key]), strength)
    for key, value in (
        ("key_energy", 15 + 41 * contrast),
        ("fill_energy", 16 - 12 * contrast),
        ("rim_energy", 14 + 55 * highlight),
        ("light_size", 2.9 - 2.1 * contrast),
    ):
        stage[key] = lerp(stage[key], value)
    d["key_angle"] = lerp(d.get("key_angle", 0), -36 - 75 * profile["light_balance"])
    d["key_tint"] = mix(d.get("key_tint", "#FFFFFF"), palette[0], .08 * strength)
    original = rep["color"]["palette"]
    # Keep chain/secondary/sequence assignments and any explicit annotations.
    scheme = rep["color"]["scheme"]
    alternate = len(palette) > 1 and math.dist(channels(palette[0]), channels(palette[1])) > 105
    if scheme == "uniform" and alternate and rep["style"] in ("cartoon", "ribbon") and strength >= .5:
        rep["color"]["scheme"] = "sequence"
    count = max(len(original), len(palette) if rep["color"]["scheme"] == "sequence" else 1)
    colors = [mix(original[i % len(original)], palette[i % len(palette)], strength) for i in range(count)]
    rep["color"]["palette"] = colors

    current = subject_graph(d)
    finish = next((n for n in current["nodes"] if n["op"] == "principled"), {}) if current else {}
    edge = mix(colors[0], palette[-1], .8 * strength)
    rim = mix(edge, "#FFFFFF", .08 + highlight * .34)
    graph = material_graph(
        "reference_finish", colors[0] if scheme == "element" else None,
        rim=rim, roughness=lerp(finish.get("roughness", .34), .77 - .62 * highlight),
        coat=lerp(finish.get("coat", 0), .08 + .80 * highlight),
        metallic=lerp(finish.get("metallic", 0), .18 * contrast),
        opacity=finish.get("opacity", 1),
    )
    replace_graph(d, graph)
    d["bindings"]["subject"] = graph["id"]
    if rep.get("project") == "dna_rails":
        d["bindings"]["details"] = graph["id"]
    recipe.validate()


def refine(recipe, observed):
    """Bounded visual correction from a real preview. Never moves the camera."""
    r = Recipe(deepcopy(recipe))
    d = r["design"]
    target = d["reference"]
    gain = target["strength"] * .65

    def adjust(color, expected, rendered):
        return color_hex(c + gain * (a - b) for c, a, b in
                         zip(channels(color), channels(expected), channels(rendered)))

    for key in ("background", "background_top"):
        r["stage"][key] = paper(adjust(r["stage"][key], paper(target[key]), observed[key]))
    colors = r["represent"]["color"]["palette"]
    for i, color in enumerate(colors):
        expected = target["palette"][i % len(target["palette"])]
        actual = min(observed["palette"], key=lambda c: math.dist(channels(c), channels(expected)))
        colors[i] = adjust(color, expected, actual)
    graph = subject_graph(d)
    for node in graph["nodes"] if graph else ():
        if node["op"] == "principled":
            change = gain * (observed["highlight"] - target["highlight"])
            node["roughness"] = round(min(1, max(.05, node["roughness"] + change)), 4)
        if node["id"] == "base" and node["op"] == "color":
            node["color"] = colors[0]
    shift = 1 + gain * (target["contrast"] - observed["contrast"])
    r["stage"]["key_energy"] = round(max(.01, min(100, resolved(r["stage"]["key_energy"]) * shift)), 4)
    r.validate()
    return r
