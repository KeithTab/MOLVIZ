"""Camera framing, input freshness and composition in the Linux workbench."""

from base64 import b64decode

import numpy as np
import pytest

from molviz.cli import ROOT
from molviz.config import Recipe
from molviz.desktop.workbench import Workbench


@pytest.mark.parametrize("dimensions", [(1920, 1080), (1600, 1600), (1080, 1920)])
def test_studio_frame_and_vertex_colors(tmp_path, dimensions):
    from molviz.desktop.view_camera import Camera

    service = Workbench(tmp_path)
    recipe = service.recipe(recipe=Recipe.load("figure_sequence_v1"), migrate=True)
    recipe["render"]["resolution"] = [
        dict(value=size, min=640, max=2160) for size in dimensions
    ]
    result = service.structure(str(ROOT / "assets/1MBO.pdb"), recipe)
    assert result["resolution"] == list(dimensions)
    mesh = result["mesh"]
    vertices = np.frombuffer(b64decode(mesh["vertices"]), np.float32).reshape(-1, 3)
    colors = np.frombuffer(b64decode(mesh["colors"]), np.uint8).reshape(-1, 3)
    normals = np.frombuffer(b64decode(mesh["normals"]), np.float32).reshape(-1, 3)
    indices = np.frombuffer(b64decode(mesh["indices"]), np.uint32)
    assert vertices.shape == colors.shape == normals.shape
    assert np.isfinite(normals).all() and indices.max() < len(vertices)
    assert all(
        np.any((colors == list(bytes.fromhex(color[1:]))).all(axis=1))
        for color in recipe["represent"]["color"]["palette"]
    )
    camera = Camera(result["camera"], vertices, dimensions[0] / dimensions[1])
    xy, depth = camera.project(vertices)
    assert depth.min() > 0 and xy.min() > 0 and xy.max() < 1


def test_changed_structure_requires_reimport(tmp_path):
    service = Workbench(tmp_path)
    local = tmp_path / "新结构.cif"
    local.write_bytes((ROOT / "assets/1AKI.cif").read_bytes())
    recipe = Recipe.load("hero_v1")
    first = service.structure(str(local), recipe)
    assert first["kind"] == "mmcif" and first["residues"] > 0
    with local.open("ab") as stream:
        stream.write(b"\n")
    with pytest.raises(ValueError, match="changed on disk"):
        service.start("render", {"input": str(local)}, version=first["version"])
    second = service.structure(str(local), recipe)
    assert second["version"] != first["version"] and second["path"] == str(local)


def test_macro_camera_follows_available_target(tmp_path):
    service = Workbench(tmp_path)
    recipe = Recipe.load("design_site_macro_v1")
    apo = service.structure(str(ROOT / "assets/1AKI.cif"), recipe)
    assert any("No multi-atom ligand" in note for note in apo["notes"])
    np.testing.assert_allclose(
        apo["camera"]["view"]["target"], service.molecule.structure.central_residue().xyz
    )
    holo = service.structure(str(ROOT / "assets/1MBO.pdb"), recipe)
    assert not any("No multi-atom ligand" in note for note in holo["notes"])
    np.testing.assert_allclose(
        holo["camera"]["view"]["target"], service.molecule.structure.ligand_center("HEM")
    )


def test_camera_validation_and_preset_constraints():
    recipe = Recipe.load("hero_v1")
    recipe["constraints"]["no_clipping"] = False
    with pytest.raises(ValueError, match="explicit camera"):
        recipe.validate()
    recipe["camera"]["view"] = dict(
        target=[0, 0, 0], up=recipe["camera"]["direction"], distance=20
    )
    with pytest.raises(ValueError, match="independent"):
        recipe.validate()
    recipe["camera"]["view"]["up"] = [0, 0, 1]
    recipe.validate()


def test_cover_layout_and_manual_view():
    from molviz.desktop.view_camera import Camera

    recipe = Recipe.load("design_cover_v1")
    recipe["camera"].update(headroom=0.2, dof=True)
    points = np.array([[-4, -2, -12], [3, 2, 10], [0, 0, 3]], dtype=float)
    camera = Camera(recipe["camera"], points, 0.75)
    xy, _ = camera.project(points)
    assert xy[:, 1].min() >= recipe["camera"]["headroom"] and xy.max() < 1
    camera.pan(14, 20, 600)
    camera.apply(recipe)
    restored = Camera(recipe["camera"], points, 0.75)
    assert np.allclose(camera.project(points)[0], restored.project(points)[0])
    recipe["camera"]["focus_ligand"] = "absent"
    with pytest.raises(ValueError, match="Ligand focus"):
        recipe.validate()
