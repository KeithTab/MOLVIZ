"""Numerical and topology parity for the portable and C++ geometry implementations."""

from array import array
from itertools import permutations
import math

import numpy as np
import pytest

from config import ROOT, Recipe
from data import load_structure
from geometry import backend, backbone_mesh, reference
from molviz.desktop.molecule import guide_backbone, triangles


def test_backend_policy(monkeypatch):
    monkeypatch.setenv("MOLVIZ_GEOMETRY", "python")
    assert backend._load() is None

    def missing(*args):
        raise ImportError("No native extension")

    monkeypatch.setattr(backend, "import_module", missing)
    monkeypatch.setenv("MOLVIZ_GEOMETRY", "auto")
    assert backend._load() is None
    monkeypatch.setenv("MOLVIZ_GEOMETRY", "native")
    with pytest.raises(ImportError, match="No native"):
        backend._load()
    monkeypatch.setenv("MOLVIZ_GEOMETRY", "unknown")
    with pytest.raises(ValueError, match="MOLVIZ_GEOMETRY"):
        backend._load()


@pytest.mark.parametrize("sides,style,scheme", [(8, "ribbon", "chain"), (14, "cartoon", "secondary"),
                                                  (12, "cartoon", "sequence")])
def test_backbone_and_viewport_are_identical(monkeypatch, sides, style, scheme):
    recipe = Recipe.load("hero_v1")
    chain = load_structure(ROOT / "assets/1MBO.pdb", recipe["data"])
    points = [a.xyz for a in chain.residues.values()]
    spec = dict(recipe["represent"], style=style, color={"scheme": scheme})
    args = points, spec, 5, 2, sides
    with monkeypatch.context() as m:
        m.setattr(backend, "_native", None)
        expected, polygons, bands = backbone_mesh(*args)
    vertices, faces, colors = backbone_mesh(*args)
    assert colors == bands and faces == polygons
    np.testing.assert_allclose(vertices, expected, rtol=0, atol=1e-12)
    xyz, indices, guide_bands = guide_backbone(*args)
    np.testing.assert_array_equal(indices, triangles(polygons))
    np.testing.assert_array_equal(xyz.astype("f4"), np.asarray(expected, dtype="f4"))
    assert guide_bands == bands


def test_curves_taper_reverse_and_degenerate():
    points = [(0., 0., 0.), (1., 0., 0.), (-.5, .00001, 0.), (-1., .1, 1.)]
    for n in (1, 3, 7):
        path = backend.catmull_rom(points, n)
        np.testing.assert_allclose(path, reference.catmull_rom(points, n), rtol=0, atol=1e-14)
        rings = [[(.5, 0.), (0., 1 + .01 * i), (-.5, -.6)] for i in range(len(path))]
        actual, faces = backend.sweep(path, rings)
        expected, polygons = reference.sweep(path, rings)
        np.testing.assert_allclose(actual, expected, rtol=0, atol=1e-12)
        assert faces == polygons
    with pytest.raises(ValueError, match="Degenerate backbone"):
        backend.sweep([points[0]] * 2, [rings[0]] * 2)


def assert_contour_matches_reference(monkeypatch, *args):
    with monkeypatch.context() as m:
        m.setattr(backend, "_native", None)
        expected, polygons = backend.contour_map(*args)
    vertices, faces = backend.contour_map(*args)
    assert faces == polygons
    np.testing.assert_allclose(vertices, expected, rtol=0, atol=1e-13)


@pytest.mark.parametrize("order", list(permutations(range(3))))
def test_crossings_exact_corners_and_mapped_axes(monkeypatch, order):
    grid = np.random.default_rng(11).integers(-3, 4, (9, 7, 6), dtype=np.int16)
    # Non-contiguous memory, negative starts and many corners precisely on the level.
    assert_contour_matches_reference(
        monkeypatch, grid[::2, ::2, ::2], 0., [-10., .2, 4.], (1.5, 1., 3.5), order, 2,
    )


@pytest.mark.parametrize("dtype", ["<f4", ">f4", "<f8", ">i2", "<i4", "<u2", "<f2"])
def test_mapped_volume_precision_and_byte_order(monkeypatch, tmp_path, dtype):
    samples = np.arange(60).reshape(3, 4, 5)
    offset = 2**25 if dtype in {"<f8", "<i4"} else 0
    path = tmp_path / "volume"
    (samples + offset).astype(dtype).tofile(path)
    # Match mrcfile's explicit native or opposite byte order in the buffer protocol.
    explicit = np.dtype(dtype).newbyteorder(dtype[0])
    grid = np.memmap(path, mode="r", dtype=explicit, shape=samples.shape)
    assert_contour_matches_reference(
        monkeypatch, grid, offset + 18.5, [-2., 4., 6.], (1., 2., 1.), (2, 1, 0), 1,
    )


@pytest.mark.parametrize("points,step,sigma,level", [
    ([(-2., 0., 0.)], 1., 1., 1.),
    ([(0., 0., 0.)], .65, 1., .45),
    ([(1., 2., 3.), (1., 2., 3.), (-7., .53, 4.2), (0., 0., -.2)], .75, 1.2, .7),
    ([(0., 0., 0.)], 1., .9, 1.1),
])
def test_envelope_order_and_empty_contour(points, step, sigma, level):
    expected, polygons = reference.envelope(points, step, sigma, level)
    vertices, faces = backend.envelope(points, step, sigma, level)
    assert polygons == faces
    np.testing.assert_allclose(expected, vertices, rtol=0, atol=1e-13)
    assert all(math.isfinite(x) for vertex in vertices for x in vertex)


def test_face_budget_applies_to_the_last_cell():
    grid = np.indices((2, 2, 2))[2]
    with pytest.raises(ValueError, match="too detailed"):
        reference.contour_cells(grid, [(0, 0, 0)], .5, [0.] * 3, [1.] * 3, (0, 1, 2), 1, face_budget=1)


@pytest.mark.skipif(backend.backend_name() != "native", reason="Optional C++ extension is disabled")
def test_native_rejects_invalid_buffer_sizes_and_unbounded_work():
    ext = backend._native
    xyz = array("d", [0., 0., 1.])
    with pytest.raises(TypeError, match="buffer"):
        ext.spline(b"unsafe", 2)
    with pytest.raises(ValueError, match="finite"):
        ext.spline(array("d", [0, 1, float("nan")]), 1)
    with pytest.raises(ValueError, match="dimensions"):
        ext.sweep(xyz * 2, xyz, 5)
    with pytest.raises(ValueError, match="budget"):
        ext.envelope(xyz, .00001, 1., 1.)
    with pytest.raises(ValueError, match="index range"):
        ext.envelope(array("d", [1.e30, 0., 0.]), 1., 1., .5)
    with pytest.raises(ValueError, match="shape"):
        ext.volume(xyz, (2, 2, 2), 0., (0.,) * 3, (1.,) * 3, (0, 1, 2), 1)
    with pytest.raises(ValueError, match="dimensions"):
        ext.volume(xyz, (2, 2, -1), 0., (0.,) * 3, (1.,) * 3, (0, 1, 2), 1)
    with pytest.raises(ValueError, match="transform"):
        ext.volume(xyz, (2, 2, 2), 0., (0.,) * 3, (1.,) * 3, (1, 3, 2), 1)
