"""Recipe loading and validation against the bundled JSON Schema vocabulary."""

import json
import math
import re
from copy import deepcopy
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SCHEMA = json.loads((ROOT / "recipes/schema.json").read_text())
CATALOG = json.loads((ROOT / "recipes/catalog.json").read_text(encoding="utf8"))
LUMINOUS_LAB = CATALOG["luminous_lab"]
LAB_IDS = {key for series in LUMINOUS_LAB.values() for key in series}
PROJECT_LIBRARIES = {"Luminous Lab": LUMINOUS_LAB, "Brady Johnston": CATALOG["brady_johnston"]}
PROJECT_IDS = {key for groups in PROJECT_LIBRARIES.values() for series in groups.values() for key in series}


def preset_groups():
    """Group built-in presets and include independently added recipe files."""
    groups = dict(CATALOG["groups"])
    known = {key for entries in groups.values() for key in entries}
    reserved = known | PROJECT_IDS | {"catalog", "schema"}
    local = {
        path.stem: path.stem
        for path in sorted((ROOT / "recipes").glob("*.json"))
        if path.stem not in reserved
    }
    if local:
        groups["Local recipes"] = local
    return groups


def check(value, rule, path):
    if "$ref" in rule:
        return check(value, SCHEMA["$defs"][rule["$ref"].split("/")[-1]], path)
    if "oneOf" in rule:
        # Disjoint tagged variants have one useful error path, even in large graphs.
        for tag in ("op", "kind"):
            if isinstance(value, dict) and tag in value:
                for branch in rule["oneOf"]:
                    if branch.get("properties", {}).get(tag, {}).get("enum") == [value[tag]]:
                        return check(value, branch, path)
        errors = []
        for branch in rule["oneOf"]:
            try:
                check(value, branch, path)
            except ValueError as error:
                errors.append(str(error))
        if len(errors) != len(rule["oneOf"]) - 1:
            raise ValueError(
                f"{path}: expected one matching form ({' | '.join(errors)})"
            )
        return
    if "enum" in rule:
        if not any(
            type(value) is type(option) and value == option for option in rule["enum"]
        ):
            raise ValueError(f"{path}: select from {rule['enum']}")
        return
    kind = rule["type"]
    types = {
        "object": (dict,),
        "integer": (int,),
        "number": (int, float),
        "array": (list,),
        "string": (str,),
    }
    if not isinstance(value, types[kind]) or isinstance(value, bool):
        raise ValueError(f"{path}: expected {kind}")
    if kind == "object":
        fields = rule["properties"]
        wrong = (set(value) - fields.keys()) | (set(rule["required"]) - value.keys())
        if wrong:
            raise ValueError(f"{path}: fix extra or missing fields {sorted(wrong)}")
        for key, item in value.items():
            check(item, fields[key], f"{path}.{key}")
        if (
            set(fields) == {"min", "max", "value"}
            and not value["min"] <= value["value"] <= value["max"]
        ):
            raise ValueError(f"{path}: value must lie within declared bounds")
    elif kind == "array":
        if not rule["minItems"] <= len(value) <= rule["maxItems"]:
            raise ValueError(f"{path}: invalid array length")
        if rule.get("uniqueItems") and len(set(map(repr, value))) != len(value):
            raise ValueError(f"{path}: duplicate items")
        for i, item in enumerate(value):
            check(item, rule["items"], f"{path}[{i}]")
    elif kind == "string":
        if (
            not rule.get("minLength", 0)
            <= len(value)
            <= rule.get("maxLength", math.inf)
        ):
            raise ValueError(f"{path}: invalid string length")
        if "pattern" in rule and not re.fullmatch(rule["pattern"], value):
            raise ValueError(f"{path}: invalid format")
    elif not rule["minimum"] <= value <= rule["maximum"]:
        raise ValueError(
            f"{path}: expected {rule['minimum']} through {rule['maximum']}"
        )


def resolved(value):
    if isinstance(value, list):
        return [resolved(item) for item in value]
    if isinstance(value, dict):
        if set(value) == {"value", "min", "max"}:
            return value["value"]
        return {key: resolved(item) for key, item in value.items()}
    return value


class Recipe(dict):
    @classmethod
    def load(cls, path):
        path = Path(path)
        if not path.is_file() and re.fullmatch(r"[a-z][a-z0-9_]*", str(path)):
            path = ROOT / "recipes" / (str(path) + ".json")
        recipe = cls(json.loads(path.read_text(encoding="utf8")))
        recipe.validate()
        return recipe

    def validate(self):
        check(self, SCHEMA, "recipe")
        allowed = self["constraints"]["allowed_objects"]
        if self["meta"]["version"] == 2:
            if "design" not in self:
                raise ValueError("Recipe v2 requires a design.")
            if __package__:
                from .composition.contract import validate_design
            else:
                from composition.contract import validate_design
            validate_design(self)
        elif ("design" in self or "molecular_layer" in allowed or len(allowed) > 6
              or self["provenance"]["license"] != "CC0-1.0"):
            raise ValueError("Use recipe v2 for designs and molecular layers.")
        if self["data"]["source"] == "map":
            if (
                self["represent"]["style"] != "density"
                or self["annotate"]
                or self["represent"]["ligand"]
            ):
                raise ValueError(
                    "A standalone map requires density style and an empty molecular selection."
                )
            if not {"isovalue", "stride"} <= self["data"].keys():
                raise ValueError("Supply data.isovalue and data.stride for a map.")
        elif self["represent"]["style"] == "density":
            raise ValueError("Density style requires an MRC map.")
        rep, camera = self["represent"], self["camera"]
        project = rep.get("project")
        if project:
            roles = {"residue_neighborhood": "selection_detail", "deposited_ensemble": "model_trace",
                     "schematic_bilayer": "schematic_lipid", "dna_rails": "dna_detail"}
            if rep["style"] not in ("cartoon", "ribbon") or roles[project] not in self["constraints"]["allowed_objects"]:
                raise ValueError("A Johnston project requires a backbone representation and its project geometry role.")
        for option, owner in (("detail_radius", "residue_neighborhood"), ("alternate_models", "deposited_ensemble")):
            if (option in rep) != (project == owner):
                raise ValueError(f"{option} belongs to the {owner} project.")
        if "ligand_atom" in rep and rep["ligand"] in ("", "*"):
            raise ValueError("A ligand instance needs a named residue and one of its atom serials.")
        for item in self["annotate"]:
            if item["type"] == "residue_label" and ("resname" in item) != ("residue" in item):
                raise ValueError("Specify both a residue name and number for a named residue label.")
        if "site_anchor" in rep and (rep["ligand"] or self["data"]["source"] == "map"):
            raise ValueError("A protein composition anchor requires a protein selection with an empty ligand name.")
        has_site = bool(rep["ligand"] or rep.get("site_anchor"))
        scheme = rep["color"]["scheme"]
        if (rep["style"] == "surface") != (scheme in ("element", "site_distance")):
            raise ValueError(
                "A surface requires element or site-distance coloring"
            )
        if (scheme == "site_distance") != ("distance_step" in rep["color"]) or (
            scheme == "site_distance" and not has_site
        ):
            raise ValueError("Site-distance coloring requires a composition anchor and distance_step in angstroms.")
        cuts = [a for a in self["annotate"] if a["type"] == "cutaway"]
        for cut in cuts:
            if len(cut.keys() & {"normal", "through_site", "through_fold"}) != 1 or (
                cut.get("through_site") and not has_site
            ):
                raise ValueError("Choose one cut plane with a fixed normal, a fold center, or a composition anchor.")
        if "inner_cartoon" in rep and (rep["style"] != "surface" or not cuts or
                                       "cartoon" not in self["constraints"]["allowed_objects"]):
            raise ValueError("An inner cartoon requires a sectioned surface and an allowed cartoon role.")
        if "site_width" in camera and (not has_site or self["constraints"]["no_clipping"]):
            raise ValueError("A site crop requires a composition anchor and permission to crop.")
        if "site_light_energy" in self["stage"] and not has_site:
            raise ValueError("A site light requires a composition anchor.")
        if self["render"].get("contact_shadow") and (
            self["render"]["engine"] != "cycles" or not self["render"].get("transparent")
        ):
            raise ValueError("Contact shadow requires Cycles and a transparent render.")
        if not any(resolved(self["camera"]["direction"])):
            raise ValueError("camera.direction: supply a nonzero viewing direction")
        focus = self["camera"].get("focus_ligand")
        if focus and (not rep["ligand"] or focus not in ("*", rep["ligand"]) or not camera["dof"]):
            raise ValueError("Ligand focus requires depth of field and a represented ligand of that name.")
        view = self["camera"].get("view")
        if view:
            back = resolved(self["camera"]["direction"])
            up = view["up"]
            if math.hypot(*up) < 1e-6 or math.hypot(*back) < 1e-6 or abs(
                sum(x*y for x, y in zip(up, back)) / (math.hypot(*up) * math.hypot(*back))
            ) > 0.99999:
                raise ValueError("camera.view.up must be independent of camera.direction")
        elif not self["constraints"]["no_clipping"] and "site_width" not in camera:
            raise ValueError("Cropping requires an explicit camera.view")
        if self["represent"]["style"] not in self["constraints"]["allowed_objects"]:
            raise ValueError(
                "constraints.allowed_objects: include the protein representation"
            )

    def save(self, path):
        self.validate()
        Path(path).write_text(json.dumps(self, indent=2) + "\n", encoding="utf8")


def _resolve_residue_label(item, structure):
    if "resname" in item:
        matches = [a for a in structure.residues.values()
                   if a.resname == item["resname"] and a.seq == item["residue"]]
        if len(matches) != 1:
            return None, f"Skipped label {item['resname']} {item['residue']}: no unique residue in this selection."
        atom = matches[0]
    else:
        atom = structure.central_residue()
    label = dict(type="callout_label", chain=atom.chain, residue=atom.seq, insertion=atom.insertion,
                 resname=atom.resname, atom_serial=atom.serial, color=item["color"],
                 text=f"{atom.resname.title()} {atom.seq}{atom.insertion}")
    return label, f"Residue label on {atom.chain} {label['text']} (atom {atom.serial})."


def adapt_to_structure(recipe, structure):
    """Resolve optional preset subjects after model, chain and altloc selection."""
    project = recipe["represent"].get("project")
    notes = []
    if project == "deposited_ensemble" and structure.conformers == {}:
        notes.append("No compatible alternate models in this selection. Showing the deposited reference alone.")
    if project == "dna_rails" and not any(a.name in ("C4'", "C4*") and a.resname in ("DA", "DC", "DG", "DT")
                                          and not a.hetero for a in structure.atoms):
        notes.append("No deposited DNA sugars in this selection. Showing the protein alone.")
    if project == "schematic_bilayer":
        notes.append("Illustrative lipid patch below the protein. Membrane placement is schematic.")
    ligand = recipe["represent"]["ligand"]
    auto_label = any(a["type"] == "residue_label" for a in recipe["annotate"])
    if not ligand and not auto_label:
        return recipe, notes
    effective = Recipe(deepcopy(recipe))
    rep, cam = effective["represent"], effective["camera"]
    if ligand == "*":
        atom = structure.primary_ligand()
        if atom:
            ligand = rep["ligand"] = atom.resname
            rep["ligand_atom"] = atom.serial
            notes.append(f"Selected ligand {ligand} {atom.chain} {atom.seq}{atom.insertion} (atom {atom.serial}).")
    if cam.get("focus_ligand") == "*":
        cam["focus_ligand"] = ligand
    for item in effective["annotate"]:
        if item.get("target") == "*":
            item["target"] = ligand
    atoms = structure.ligand_atoms(ligand, rep.get("ligand_atom"))
    missing = bool(ligand) and not atoms
    if missing:
        rep["ligand"] = ""
        serial = rep.pop("ligand_atom", None)
        if ligand == "*":
            notes.append("No multi-atom ligand in this selection. Rendering the protein.")
        elif serial is not None:
            notes.append(f"No {ligand} matches atom {serial} in this selection. Rendering the protein.")
        else:
            notes.append(f"{ligand} is absent from this selection. Rendering the protein without {ligand}.")
        ligand_focus = cam.pop("focus_ligand", None)
        if (
            ligand_focus
            or project == "residue_neighborhood"
            or "site_width" in cam
            or "site_light_energy" in effective["stage"]
            or rep["color"]["scheme"] == "site_distance"
            or any(a.get("through_site") for a in effective["annotate"])
        ):
            rep["site_anchor"] = "protein_center"
            atom = structure.central_residue()
            notes.append(f"Protein reference for site effects: {atom.chain or '(blank chain)'} "
                         f"{atom.resname} {atom.seq}{atom.insertion} CA (atom {atom.serial}).")
    annotations = []
    for item in effective["annotate"]:
        if missing and item["type"] in ("ligand_highlight", "halo") and item["target"] == ligand:
            continue
        if item["type"] == "ligand_highlight" and item["target"] == ligand and not any(a.element == "C" for a in atoms):
            notes.append(f"{ligand} has no carbon highlight. Using element colors.")
            continue
        if item["type"] == "residue_label":
            item, note = _resolve_residue_label(item, structure)
            notes.append(note)
            if item is None:
                continue
        if item["type"] == "callout_label":
            residues = structure.label_residues(item)
            if len(residues) != 1 or residues[0].resname != item.get("resname", residues[0].resname):
                notes.append(f"Skipped label '{item['text']}' because its residue could not be identified.")
                continue
        if missing and item["type"] == "cutaway":
            normal, offset = structure.section_plane(item, effective)
            low, high = structure.protein_depth_range(normal)
            if high - low < 1e-6:
                notes.append("Skipped the section because the protein has no depth along the cut normal.")
                continue
            if not low < offset < high:
                item["offset"] += (low + high) / 2 - offset
                notes.append("Moved the cut plane inside the selected protein.")
        annotations.append(item)
    effective["annotate"] = annotations
    if not any(a["type"] == "cutaway" for a in annotations):
        rep.pop("inner_cartoon", None)
    effective.validate()
    return effective, notes
