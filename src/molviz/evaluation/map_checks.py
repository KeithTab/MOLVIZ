"""Run using Blender's embedded Python to test grid orientation and physical scale."""

import tempfile
import sys
from pathlib import Path

import mrcfile
import numpy as np

if not __package__:  # Blender runs this file directly.
    sys.path.append(str(Path(__file__).resolve().parents[2]))

from molviz.structures import load_map

with tempfile.TemporaryDirectory() as tmp:
    grid = Path(tmp) / "axis.mrc"
    with mrcfile.new(grid) as m:
        m.set_data(np.indices((3, 4, 5), dtype=np.float32)[2])
        m.voxel_size = (2, 3, 4)
        # Columns advance along world Y, rows along Z and sections along X.
        m.header.mapc, m.header.mapr, m.header.maps = 2, 3, 1
        m.header.nxstart, m.header.nystart, m.header.nzstart = 4, 2, 7
    contour = load_map(grid, dict(isovalue=1.5, stride=1))
    vertices, faces, info = contour.density
    coords = np.array(vertices) + contour.center
    assert np.allclose(coords[:, 1], (4 + 1.5) * 3)
    assert np.allclose(coords.min(axis=0), (14, 16.5, 8))
    assert np.allclose(coords.max(axis=0), (18, 16.5, 20))
    for face in faces:
        a, b, c = coords[list(face)]
        assert np.cross(b - a, c - a)[1] < 0
    with mrcfile.open(grid, mode="r+") as m:
        m.header.origin.x, m.header.origin.y, m.header.origin.z = (1, 2, 3)
    contour = load_map(grid, dict(isovalue=2.5, stride=1))
    coords = np.array(contour.density[0]) + contour.center
    assert np.allclose(coords[:, 1], 9.5)
    try:
        load_map(grid, dict(isovalue=10, stride=1))
    except ValueError as error:
        assert "isovalue" in str(error)
    else:
        raise AssertionError("Empty density contour was accepted")
print(
    "[MOLVIZ] MRC axis permutation, voxel spacing, starts, origin, winding and threshold passed."
)
