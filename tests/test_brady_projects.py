"""Input identity and fallback checks for the Johnston project recipes."""

import pytest

from config import ROOT, Recipe, adapt_to_structure, resolved
from data import load_recipe_structure, load_structure, sub
from geometry.projects import project_parts


def prepare(key, path, **selection):
    recipe = resolved(Recipe.load(key))
    recipe["data"].update(selection)
    structure = load_recipe_structure(path, recipe)
    recipe, notes = adapt_to_structure(recipe, structure)
    return structure, recipe, notes


def test_model_limit_and_reference_frame():
    path = ROOT / "assets/1D3Z.pdb"
    structure, recipe, _ = prepare("bj_ensemble_v1", path, model=3)
    assert list(structure.conformers) == [1, 2, 4, 5]
    first = load_structure(path, dict(recipe["data"], model=1))
    a = next(iter(first.residues.values()))
    expected = tuple(
        x + y - z for x, y, z in zip(a.xyz, first.center, structure.center)
    )
    assert structure.conformers[1][0][0] == pytest.approx(expected)
    single, _, notes = prepare("bj_ensemble_v1", ROOT / "assets/1MBO.pdb")
    assert not single.conformers and notes


def test_dna_only_and_protein_only(tmp_path):
    lines = (ROOT / "assets/1LMB.pdb").read_text().splitlines()
    path = tmp_path / "strand.pdb"
    path.write_text(
        "\n".join(x for x in lines if x.startswith("ATOM") and x[21] == "1") + "\n"
    )
    dna, recipe, _ = prepare("bj_dna_v1", path)
    assert not dna.residues
    _, metrics = project_parts(dna, recipe)
    assert (
        metrics["strands"] == ["1"]
        and metrics["dna_sugars"] == metrics["base_plates"] == 20
    )
    apo, recipe, notes = prepare("bj_dna_v1", ROOT / "assets/1AKI.pdb")
    assert project_parts(apo, recipe)[0] == {} and notes


def test_geometric_neighborhood_is_a_compound_selection():
    for filename, reference in (
        ("1MBO.pdb", "ligand"),
        ("1AKI.pdb", "central protein CA"),
    ):
        s, recipe, _ = prepare("bj_neighborhood_v1", ROOT / "assets" / filename)
        _, m = project_parts(s, recipe)
        ids = set(m["detail_atom_ids"])
        assert m["reference"] == reference and ids
        assert all(
            not a.hetero and a.name not in ("CA", "C", "N", "O", "OXT")
            for a in s.atoms
            if a.serial in ids
        )
        targets = s.ligand_atoms(
            recipe["represent"]["ligand"], recipe["represent"].get("ligand_atom")
        ) or [s.central_residue()]
        nearby = {
            a.residue
            for a in s.atoms
            if not a.hetero
            and a.element not in ("H", "D")
            and any(sum(x * x for x in sub(a.xyz, t.xyz)) <= 4.5**2 for t in targets)
        }
        expected = {
            a.serial
            for a in s.atoms
            if a.residue in nearby
            and not a.hetero
            and a.name not in ("CA", "C", "N", "O", "OXT")
            and a.element not in ("H", "D")
        }
        assert ids == expected
