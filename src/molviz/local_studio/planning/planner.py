"""Recipe retrieval and schema-constrained edits shared by the planner and critic."""

import copy
import re

from molviz.local_studio.compiler import Recipe, PROJECT_IDS, preset_groups

# Intent phrases distinguish the shipped shots in either supported brief language.
INTENTS = {
    "bj_neighborhood_v1": ("side-chain neighborhood", "residue neighborhood", "side chain neighborhood", "侧链邻域", "残基邻域"),
    "bj_ensemble_v1": ("deposited conformers", "nmr ensemble", "conformer overlay", "构象叠合", "构象叠加"),
    "bj_bilayer_v1": ("lipid bilayer", "schematic bilayer", "脂质双层", "脂质双分子层"),
    "bj_dna_v1": ("dna base rails", "dna backbone", "dna骨架", "dna碱基", "dna 骨架"),
    "design_site_macro_v1": ("site macro", "ligand macro", "active-site macro", "位点特写", "配体微距"),
    "chemistry_shadow_v1": ("contact shadow", "接触阴影"),
    "biochemistry_inner_fold_v1": ("fold inside", "inner fold", "内部折叠", "剖面丝带"),
    "design_cover_v1": ("journal cover", "masthead", "期刊封面", "刊头"),
    "chemistry_plate_v1": ("outlined plate", "transparent plate", "透明底描边", "化学插图"),
    "biochemistry_section_v1": ("section material", "sectioned surface", "section face", "cutaway", "section plane", "剖切", "剖面", "剖面材质", "切面材质"),
    "figure_chains_v1": ("color by chain", "chain materials", "按链", "区分链"),
    "pocket_residue_v1": ("callout", "his 93", "his93", "label", "标注", "标签"),
    "figure_vdw_v1": (
        "space-filling",
        "space filling",
        "van der waals",
        "surface",
        "范德华",
        "表面",
    ),
    "pocket_cpk_v1": ("cpk", "ligand", "heme", "haem", "hem pocket", "binding pocket", "配体", "血红素"),
    "figure_sequence_v1": ("sequence", "rainbow", "序列", "彩虹"),
    "figure_secondary_v1": ("secondary", "helix and loop", "二级结构", "螺旋和环"),
    "ribbon_topology_v1": ("ribbon", "topology", "拓扑", "丝带"),
    "hero_v1": ("hero", "cover", "封面", "studio", "全貌"),
}
EDITABLE = {
    "data.isovalue",
    "data.stride",
    "stage.preset",
    "camera.lens",
    "camera.roll",
    "camera.framing",
    "camera.direction",
    "camera.fstop",
    "camera.dof",
    "stage.background",
    "stage.key_energy",
    "stage.fill_energy",
    "stage.rim_energy",
    "stage.light_size",
    "represent.width",
    "represent.thickness",
    "represent.loop_radius",
    "represent.color.palette",
}


def list_recipes():
    basic = [key for entries in preset_groups().values() for key in entries]
    return {key: Recipe.load(key) for key in [*basic, *sorted(PROJECT_IDS)]}


def named_ligand(brief, structure=None):
    if re.search(r"(?<![a-z0-9])(?:heme|haem|hem)(?![a-z0-9])|血红素", brief, re.I):
        return "HEM"
    if structure:
        names = {a.resname for a in structure.atoms if a.hetero and a.resname not in ("HOH", "WAT", "DOD")}
        return next((word for word in re.findall(r"[A-Z0-9]+", brief.upper()) if word in names), None)
    return None


def candidates(brief, recipes, structure):
    query = brief.casefold()
    if any(w in query for w in ("animation", "movie", "动画", "视频")):
        raise ValueError("The current agent supports still-image briefs.")
    if not structure.residues and "bj_dna_v1" in recipes:
        return ["bj_dna_v1"]
    ranked = []
    subject = named_ligand(brief, structure)
    for key, words in INTENTS.items():
        if key not in recipes:
            continue
        matches = [len(w) for w in words if w in query]
        if key == "pocket_cpk_v1" and subject:
            matches.append(len(subject))
        if not matches:
            continue
        # Named project compositions and explicit annotations take precedence over subject words.
        priority = 3 if key in PROJECT_IDS else 2 if key == "pocket_residue_v1" else 1
        if key == "hero_v1":
            priority = 0
        ranked.append((-priority, -max(matches), key))
    keys = [key for _, _, key in sorted(ranked)]
    fallback = ["hero_v1", "figure_chains_v1", "ribbon_topology_v1"]
    return list(dict.fromkeys(key for key in [*keys, *fallback] if key in recipes))[:3]


def requested_subjects(brief, template, structure=None):
    """Apply explicit subjects to a copy before automatic subject selection."""
    recipe = Recipe(copy.deepcopy(template))
    if recipe["represent"]["ligand"] == "*":
        recipe["represent"]["ligand"] = named_ligand(brief, structure) or "*"
    match = re.search(r"(?<![a-z0-9])([a-z]{3})\s*(-?\d+)\b", brief, re.I)
    if match:
        for item in recipe["annotate"]:
            if item["type"] == "residue_label":
                item.update(resname=match[1].upper(), residue=int(match[2]))
    return recipe


def normalize_changes(changes):
    """Accept vendor edit lists without relaxing the destination's path allowlist."""
    if isinstance(changes, dict):
        return changes
    if not isinstance(changes, list):
        raise ValueError("Return changes as an object or a list of path/value pairs.")
    result = {}
    for item in changes:
        if (not isinstance(item, dict) or set(item) != {"path", "value"}
                or not isinstance(item["path"], str) or not item["path"]):
            raise ValueError("Each change must contain just a nonempty path and a value.")
        if item["path"] in result:
            raise ValueError("A model response cannot edit the same path twice.")
        result[item["path"]] = item["value"]
    return result


def fill_recipe(template, changes):
    changes = normalize_changes(changes)
    if set(changes) - EDITABLE:
        raise ValueError(
            f"Unknown edit. Allowed parameter paths are {sorted(EDITABLE)}"
        )
    r = Recipe(copy.deepcopy(template))
    for path, value in changes.items():
        keys = path.split(".")
        field = r
        for key in keys[:-1]:
            field = field[key]
        if keys[-1] not in field:
            raise ValueError(f"The selected template has no {path} field.")
        previous = field[keys[-1]]
        if isinstance(previous, dict) and set(previous) == {"value", "min", "max"}:
            previous["value"] = value
        else:
            field[keys[-1]] = value
    r.validate()
    return r


def select_input(brief, given):
    if given:
        return given
    map_id = re.search(r"\bEMD-[0-9]{4,8}(?![0-9])", brief, re.I)
    if map_id:
        return map_id.group().upper()
    match = re.search(r"(?<![A-Za-z0-9])[0-9][A-Za-z0-9]{3}(?![A-Za-z0-9])", brief)
    if not match:
        raise ValueError(
            "Supply --pdb ID_OR_PATH or include a four-character accession in the brief."
        )
    return match.group().upper()
