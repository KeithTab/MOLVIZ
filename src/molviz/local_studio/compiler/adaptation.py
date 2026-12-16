"""Adapt optional visual details to the features in a structure."""

from copy import deepcopy

from .recipe import Recipe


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
