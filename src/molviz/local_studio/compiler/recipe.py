"""Validated recipe documents and resolved numeric bindings."""

import json
import math
from pathlib import Path

from .presets import preset_path
from .validation import SCHEMA, check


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
        path = preset_path(path)
        recipe = cls(json.loads(path.read_text(encoding="utf8")))
        recipe.validate()
        return recipe

    def validate(self):
        check(self, SCHEMA, "recipe")
        allowed = self["constraints"]["allowed_objects"]
        if self["meta"]["version"] == 2:
            if "design" not in self:
                raise ValueError("Recipe v2 requires a design.")
            from molviz.local_studio.composition.contract import validate_design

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
