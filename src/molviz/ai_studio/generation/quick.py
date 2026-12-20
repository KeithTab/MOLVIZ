"""Create a portable, editable local first pass with the same tools available to scene authors."""

from colorsys import rgb_to_hsv
from copy import deepcopy

from molviz.reference.analysis import channels, mix
from molviz.reference.transfer import measurements, readable, resolve

from ..execution.molecular import BASE, ELEMENT

FORMS = ("auto", "ribbon", "trace", "cutaway", "surface", "atoms", "sticks")


def _swatches(palette):
    """Don't alternate bright and shadow tones of one pigment across unrelated chains."""
    result = []
    hues = []
    for color in palette:
        hue, chroma, _ = rgb_to_hsv(*channels(color))
        if chroma < .17:
            if not result:
                result.append(color)
        elif all(.08 < abs(hue - other) < .92 for other in hues):
            result.append(color)
            hues.append(hue)
    return result


def quick_script(state, form="auto", view="auto"):
    from ..execution.views import LABELS

    if form not in FORMS or view not in ("auto", *LABELS):
        raise ValueError("Choose an available representation and camera.")
    style = deepcopy(state.get("style") or resolve(state["references"]))
    # Explicit reference palettes always have priority, including during replay.
    categorical = not any(not ref.get("target_chain") and measurements(ref).get("palette")
                          for ref in state.get("references", ()))
    style["elements"] = ELEMENT if categorical else {}
    style["bases"] = BASE if categorical else {}
    for key in ("reveal", "ink"):
        style[key] = state.get("settings", {}).get(key, False)
    if view == "auto":
        view = "reference" if style.get("framing") else "overall"
    for look in [style, *style["chains"].values()]:
        if "palette" in look:
            look["palette"] = [readable(c, style["background"]) for c in _swatches(look["palette"])]
            look["edges"] = [mix(c, "#F7F9FE", .34) for c in look["palette"]]
    style["shell"] = mix(style["palette"][0], "#FAF9F6", .82)
    style["rim"] = mix(style["palette"][0], "#263A4B", .27)
    return (f"# Local study · {form if form != 'auto' else style['form']} · {view} framing\n"
            f"style = {style!r}\nform = {form!r}\n"
            f"camera = frame_view({view!r})\n" + PROGRAM)


PROGRAM = """
# Interpret the same appearance against the current selection on every replay.
if density:
    mat = studio_material("Contour", style["palette"][0], style["roughness"], style["grain"], ink=style["ink"])
    add_contour("Density", mat)
else:
    # Connected ATOM-only files can describe a small molecule without a polymer backbone.
    atom_only = bool(chain_ids and bonds and not traces and not orphan_anchors)
    polymers = {}
    if not atom_only:
        for atom in atoms:
            if not atom.hetero:
                polymers.setdefault(atom.chain, []).append(atom)
    detail = 4 if len(atoms) <= 128 else 3 if len(atoms) < 12000 else 2 if len(atoms) < 70000 else 1
    length = sum(len(path) for _, path in traces)
    steps = max(2, min(9, 190000 // max(1, length)))
    sides = 14 if steps >= 6 else 8
    bases = {}
    if form == "cutaway" and polymers:
        shell = studio_material("Open envelope", style["shell"], .55, style["grain"], fill=.3, ink=style["ink"])
        rim = studio_material("Section edge", style["rim"], .32, ink=style["ink"])
        add_section("Open envelope", [a for a in atoms if not a.hetero], shell, rim,
                    spacing=.65 if len(atoms) < 16000 else 1., relief=style.get("relief", 0.))
    anchored = {(a.chain, a.segment, a.seq, a.insertion) for a in modified_atoms if a.name in ("CA", "C4'", "C4*")}
    for index, key in enumerate(polymers):
        local = style["chains"].get(key, {})
        look = dict(style, **local)
        rank = 0 if "palette" in local else index % len(look["palette"])
        shade = look["palette"][rank]
        label = "Chain " + key
        mat = studio_material(label, shade, look["roughness"], look["grain"], ink=style["ink"])
        shape = look["form"] if form == "auto" else form
        group = polymers[key]
        if shape in ("ribbon", "trace", "cutaway", "sticks"):
            edge = studio_material(label + " · edges", look["edges"][rank], look["roughness"], ink=style["ink"])
            beaded = shape == "trace"
            pieces = add_ribbon(label, mat, chain=key, edge_material=edge, steps=steps, sides=sides,
                                loop_radius=.28 if beaded else .35, trace=beaded)
            anchors = [a for a in group if a.name in ("CA", "C4'", "C4*")]
            has_sugars = any(a.name in ("C4'", "C4*") for a in anchors)
            if not pieces and not has_sugars and not (beaded and anchors):
                shape = "atoms"
            else:
                if has_sugars:
                    if style["bases"] and "palette" not in local:
                        for code, color in style["bases"].items():
                            if code not in bases:
                                bases[code] = studio_material("Base " + code, color, .34, ink=style["ink"])
                    add_bases(label + " · bases", edge, chain=key, materials={} if "palette" in local else bases)
                    if not beaded:
                        sugars = [a for a in anchors if a.name != "CA" and a not in orphan_anchors]
                        add_spheres(label + " · sugars", sugars, .58, mat, detail)
                if beaded:
                    add_spheres(label + " · sites", anchors, .61, edge, detail)
                isolated = [] if beaded else [a for a in orphan_anchors if a.chain == key]
                isolated.extend(a for a in modified_atoms if a.chain == key and
                                (a.chain, a.segment, a.seq, a.insertion) not in anchored)
                add_spheres(label + " · untraced", isolated, .5, mat, detail)
        if shape == "surface":
            add_surface(label, group, mat, .64 if len(atoms) < 16000 else 1., None, .48,
                        relief=look.get("relief", 0.))
        if shape == "atoms":
            radii = {"C": 1.7, "O": 1.52, "N": 1.55, "S": 1.8, "P": 1.8, "H": 1.2}
            add_spheres(label, group, [radii.get(a.element, 1.6) * .86 for a in group], mat, detail)
    groups = atoms if atom_only else ligands
    if groups:
        label = "Atomic selection" if atom_only else "Hetero group"
        local = style["chains"].get(chain_ids[0], {}) if atom_only and len(chain_ids) == 1 else {}
        accent = (style["accents"] or style["palette"][1:] or ["#EB9345"]) if polymers else local.get("palette", style["palette"])
        windows = reveal_hetero() if style["reveal"] and polymers else 0
        mat = studio_material(label, accent[0], .24, coat=.26, fill=.72 if windows else 0., ink=style["ink"])
        if not polymers and (form == "surface" or form == "auto" and style["form"] == "surface"):
            spacing = .3 if len(groups) <= 128 else .52 if len(groups) < 12000 else 1.
            add_surface(label, groups, mat, spacing, 1.08, .48,
                        relief=style.get("relief", 0.))
        else:
            pigments = {}
            for atom in groups:
                key = atom.element.upper()
                if style["elements"] and "palette" not in local and key not in pigments:
                    color = "#E4A23A" if polymers and key == "C" else style["elements"].get(key, "#9B81A5")
                    pigments[key] = studio_material("Element " + key, color, .28, coat=.24, fill=.5 if windows else 0., ink=style["ink"])
            filled = not polymers and (form == "atoms" or form == "auto" and style["form"] == "atoms")
            display = "filled" if filled else "sticks"
            if atom_only:
                add_atom_model(label, mat, subdivisions=detail, display=display, materials=pigments)
            else:
                add_ligand(label, mat, subdivisions=detail, display=display, materials=pigments)

if scene.get("molviz_view") in ("overall", "reference"):
    desired = style.get("framing") if scene.get("molviz_view") == "reference" else None
    camera = frame_geometry(fill=desired["fill"] if desired else .86)

# Scale lighting by the displayed subject instead of solvent outliers.
size = max(1., max((a.xyz.length for a in atoms), default=radius))
softness = style.get("softness", 0.)
if softness and not any(o.get("molviz_relief") for o in scene_parts("surface")):
    softness = 0.
studio_lighting(size, style["background"], style["background_top"], style["light_balance"],
                style["contrast"], style.get("variation", 0), style.get("brilliance", 0), softness)
if style["depth"] > .1 and camera.data.type == "PERSP":
    camera.data.dof.use_dof = True
    camera.data.dof.focus_distance = max(1., camera.get("molviz_focus", camera.location.length))
    camera.data.dof.aperture_fstop = max(.05, min(2., 28. / camera.data.dof.focus_distance) * (1.4 - style["depth"]))
"""
