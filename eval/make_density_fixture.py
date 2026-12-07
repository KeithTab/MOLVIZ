"""Generate the illustrative Cα density used by density_model_v1 (Blender Python)."""

import sys
from pathlib import Path
import mrcfile
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from data import load_structure

if __name__ == "__main__":
    source = load_structure(
        ROOT / "assets/1MBO.pdb", dict(source="pdb", model=1, chain="A", altloc="A")
    )
    coordinates = np.array([a.xyz for a in source.residues.values()]) + source.center
    origin = np.floor((coordinates.min(axis=0) - 10) / 2) * 2
    shape = np.ceil((coordinates.max(axis=0) + 10 - origin) / 2).astype(int) + 1
    z, y, x = np.indices(tuple(reversed(shape)), dtype=float) * 2
    density = np.zeros(z.shape, dtype=np.float32)
    for atom in source.residues.values():
        a, b, c = np.array(atom.xyz) + source.center - origin
        density += np.exp(-((x - a) ** 2 + (y - b) ** 2 + (z - c) ** 2) / 12.5)
    with mrcfile.new(ROOT / "assets/myoglobin_model.mrc", overwrite=True) as m:
        m.set_data(density)
        m.voxel_size = 2
        m.header.origin.x, m.header.origin.y, m.header.origin.z = origin
        m.header.label[0] = (
            b"MOLVIZ illustrative Ca density from 1MBO; Gaussian sigma 2.5 angstrom"
        )
        m.header.nlabl = 1
        m.update_header_stats()
