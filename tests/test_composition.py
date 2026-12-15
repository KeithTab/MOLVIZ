"""Versioned compiler, node graph and source-bound geometry regressions."""

import copy
import json
import math
from collections import Counter
from hashlib import sha256

import pytest

from agent.compose import compose, layer_defaults
from agent.planner import list_recipes
from cli import publish
from composition.contract import blank_recipe, graph_order, material_graph, upgrade
from composition.geometry import layer_meshes
from config import ROOT, Recipe, adapt_to_structure
from data import load_structure


def test_v1_upgrades_and_validates_without_touching_the_original(tmp_path):
    for old in list_recipes().values():
        original = copy.deepcopy(old)
        new = upgrade(old)
        new.save(tmp_path / "recipe.json")
        assert Recipe.load(tmp_path / "recipe.json") == upgrade(new)
        assert new.pop("design") == dict(layers=[], bindings={}, materials=[])
        new["meta"]["version"] = 1
        assert new == original == old
    mixed = Recipe(blank_recipe())
    mixed["meta"]["version"] = 1
    with pytest.raises(ValueError):
        mixed.validate()
    missing = Recipe.load("hero_v1")
    missing["meta"]["version"] = 2
    with pytest.raises(ValueError):
        missing.validate()


def test_graphs_allow_forward_links_but_reject_invalid_programs():
    r = Recipe(blank_recipe())
    graph = r["design"]["materials"][0]
    graph["nodes"].reverse()
    assert graph_order(graph)[-1]["op"] == "principled"
    r.validate()
    for field, value in [("op", "Python"), ("script", "print(1)"), ("color", "angle"),
                          ("roughness", math.inf), ("color", "no_node"), ("id", "base")]:
        bad = copy.deepcopy(r)
        bad["design"]["materials"][0]["nodes"][0][field] = value
        with pytest.raises(ValueError):
            bad.validate()
    for key, msg in [("shade", "cycle"), ("edge", "disconnected")]:
        broken = copy.deepcopy(graph)
        next(n for n in broken["nodes"] if n["op"] == "mix")["a"] = key
        with pytest.raises(ValueError, match=msg):
            graph_order(broken)
    r["design"]["bindings"]["ligand"] = "no_material"
    with pytest.raises(ValueError, match="Unknown material"):
        r.validate()


def layered(layers, path="1MBO.pdb"):
    r = Recipe(blank_recipe())
    r["constraints"]["allowed_objects"] += ["molecular_layer", "ball_stick"]
    r["represent"]["ligand"] = "*"
    r["design"]["layers"] = [dict(id=f"layer_{i}", material="gold",
                                      selection={"scope": "protein"})
                              | layer for i, layer in enumerate(layers)]
    r["design"]["materials"].append(material_graph("gold", "#EC9843", grain=4))
    r.validate()
    structure = load_structure(ROOT / "assets" / path, r["data"])
    return structure, adapt_to_structure(r, structure)[0]


def test_source_selections_and_optional_ligand():
    layers = [
        dict(kind="trace", radius=.5, selection=dict(scope="protein", chain="A", start=4, end=8)),
        dict(kind="ribbon", width=3, thickness=.5, selection=dict(scope="backbone", start=5, end=12)),
        dict(kind="atoms", scale=.3, selection=dict(scope="site", radius=4)),
        dict(kind="distances", cutoff=4, radius=.08, limit=6),
        dict(kind="atoms", scale=.5, selection=dict(scope="ligand")),
    ]
    structure, r = layered(layers)
    trace, ribbon, site, guides, ligand = [mesh for _, mesh in layer_meshes(structure, r)]
    ca = list(structure.residues.values())
    assert trace.serials == [a.serial for a in ca[3:8]]
    assert ribbon.serials == [a.serial for a in ca[4:12]]
    assert len(ligand.serials) == 43
    assert len(guides.guides) == 6
    atoms = {a.serial: a for a in structure.atoms}
    for g in guides.guides:
        assert g["ligand"] in ligand.serials and g["protein"] in site.serials
        assert round(math.dist(atoms[g["protein"]].xyz, atoms[g["ligand"]].xyz), 5) == g["distance"]
    structure, r = layered(layers, "1ORC.pdb")
    _, _, site, guides, ligand = [mesh for _, mesh in layer_meshes(structure, r)]
    assert site.vertices and site.notes
    assert guides.notes and not guides.vertices and not ligand.faces


def test_envelope_is_closed_finite_and_in_source_coordinates():
    structure, r = layered([dict(kind="envelope", sigma=1, spacing=.65, level=.45,
                                 selection=dict(scope="backbone", start=5, end=5))])
    _, mesh = next(layer_meshes(structure, r))
    assert len(mesh.serials) == 1 and len(mesh.faces) > 40
    atom = next(a for a in structure.atoms if a.serial == mesh.serials[0])
    edges = Counter()
    for face in mesh.faces:
        for i, a in enumerate(face):
            edges[tuple(sorted((a, face[i - 1])))] += 1
            assert 1.0 < math.dist(mesh.vertices[a], atom.xyz) < 1.5
    assert set(edges.values()) == {2}


def test_custom_profile_sweeps_and_tapers_around_source_coordinates():
    profile = layer_defaults("profile", "sweep", "gold")
    profile["selection"].update(start=4, end=5)
    profile["twist"] = 360
    structure, recipe = layered([profile])
    _, mesh = next(layer_meshes(structure, recipe))
    anchors = list(structure.residues.values())[3:5]
    assert mesh.serials == [atom.serial for atom in anchors]
    sides = len(profile["section"])
    assert len(mesh.vertices) == 13 * sides
    for ring, atom, key in [(mesh.vertices[:sides], anchors[0], "start_scale"),
                            (mesh.vertices[-sides:], anchors[1], "end_scale")]:
        center = [sum(c) / sides for c in zip(*ring)]
        assert center == pytest.approx(atom.xyz)
        assert math.dist(ring[0], center) == pytest.approx(profile["width"] * profile[key] / 2)
    draft = compose("三角截面 扭转主链 链 A 残基 4-8")
    result = draft["design"]["layers"][0]
    assert result["kind"] == "profile" and len(result["section"]) == 3
    assert result["selection"] == dict(scope="protein", chain="A", start=4, end=8)
    for invalid in [
        [[1, 0], [0, 0], [0, 1]],
        [[1, 0], [-1, 1], [-1, 1], [-1, -1]],
        [[1, 0], [-1, -1], [-1, 1]],
        [[1, 0], [-1, 1], [.2, 1], [-1, -1]],
    ]:
        with pytest.raises(ValueError, match="convex"):
            layered([dict(profile, section=invalid)])


def test_reject_invalid_selections_and_unbounded_layers():
    for layer in [
        dict(kind="atoms", scale=.2, selection=dict(scope="site")),
        dict(kind="atoms", scale=.2, selection=dict(scope="protein", start=4, end=2)),
        dict(kind="distances", limit=100000, radius=.2, cutoff=3),
        dict(kind="trace", radius=.4, selection=dict(scope="ligand")),
        dict(kind="mesh", path="/tmp/foreign"),
    ]:
        with pytest.raises(ValueError):
            layered([layer])
    with pytest.raises(ValueError):
        layered([dict(kind="atoms", scale=.2)] * 7)
    structure, r = layered([dict(kind="envelope", spacing=.55, sigma=3, level=.8)])
    with pytest.raises(ValueError, match="budget"):
        list(layer_meshes(structure, r))


def test_layer_brief_on_project_recipes_keeps_ligand_fallback_and_notes():
    for key in ("bj_bilayer_v1", "bj_dna_v1", "bj_ensemble_v1"):
        original = Recipe.load(key)
        recipe = compose("color by chain with a ligand and distances", base=original)
        structure = load_structure(ROOT / "assets/1ORC.pdb", recipe["data"])
        effective, notes = adapt_to_structure(recipe, structure)
        assert any("No multi-atom ligand" in note for note in notes)
        assert not effective["represent"]["ligand"]
        assert not next(layer_meshes(structure, effective))[1].vertices


def test_local_edits_compose_repeatedly_and_preserve_selection_intent():
    draft = compose("colored by chain with a surface and no ligand")
    assert draft["represent"]["color"]["scheme"] == "chain"
    assert draft["represent"]["color"]["palette"][0] != "#C3374C"
    assert not draft["represent"]["ligand"]
    assert draft["design"]["layers"][0]["selection"] == {"scope": "protein"}
    draft["design"]["layers"] = []
    second = compose("surface, space-filling spheres, Chain A residues 7-10", base=draft)
    assert second["design"]["layers"][0]["material"] == "envelope_2"
    assert second["design"]["layers"][1]["scale"] == 1
    assert second["design"]["layers"][1]["selection"] == dict(scope="protein", chain="A", start=7, end=10)


def test_publication_preserves_user_work_and_retires_only_unedited_exports(tmp_path):
    files = {"program": "design.py", "authored_recipe": "recipe.json"}
    (tmp_path / "scene.json").write_text("{}")
    digest = sha256(b"generated").hexdigest()
    (tmp_path / "provenance.json").write_text(json.dumps({
        key: {"sha256": digest, "filename": name} for key, name in files.items()
    }))
    for name in files.values():
        (tmp_path / name).write_text("generated")
    (tmp_path / "recipe.json").write_text("hand edited")
    first = tmp_path / "collision"
    first.mkdir()
    (first / "recipe.json").write_text("new version")
    with pytest.raises(ValueError, match="local edits"):
        publish(first, tmp_path)
    assert (tmp_path / "design.py").read_text() == "generated"
    assert (tmp_path / "recipe.json").read_text() == "hand edited"
    second = tmp_path / "v1"
    second.mkdir()
    (second / "scene.json").write_text("{}")
    publish(second, tmp_path)
    assert not (tmp_path / "design.py").exists()
    assert (tmp_path / "recipe.json").read_text() == "hand edited"
