"""Benchmark CPU geometry using bundled inputs, without starting the renderer."""

import argparse
from hashlib import sha256
import json
import os
from statistics import median
from time import perf_counter

import numpy as np

from molviz.paths import BLENDER_HOME, STRUCTURES
from molviz.local_studio.compiler import Recipe
from molviz.geometry import backbone_mesh
from molviz.structures import load_map, load_structure
from molviz.desktop.molecule import Molecule
from molviz.geometry import backend_name, envelope


def fingerprint(result):
    """Hash the float32 mesh seen by the viewport and Blender, including face order."""
    digest = sha256()

    def update(rows, dtype):
        digest.update(np.asarray(rows, dtype=dtype).tobytes())

    if isinstance(result, tuple):
        vertices, faces = result[:2]
        update(vertices, "<f4")
        update([len(face) for face in faces], "<u4")
        update([i for face in faces for i in face], "<u4")
        if len(result) == 3:
            update(result[2], "<u4")
    else:
        update(result.vertices, "<f4")
        update(result.indices, "<u4")
        update(result.normals, "<f4")
        update(result.colors, "u1")
    return digest.hexdigest()


def benchmark(repeat):
    protein = STRUCTURES / "1MBO.pdb"
    density = STRUCTURES / "myoglobin_model.mrc"
    recipe = Recipe.load("hero_v1")
    atoms = [a.xyz for a in load_structure(protein, recipe["data"]).residues.values()]
    site = BLENDER_HOME / "5.3/python/lib/python3.13/site-packages"
    if site.is_dir():
        os.environ.setdefault("MOLVIZ_MAP_SITE", str(site))
    tasks = {
        "backbone": lambda: backbone_mesh(atoms, recipe["represent"], 2, 0, 14),
        "viewport": lambda: Molecule(protein, recipe["data"]).mesh,
        "envelope": lambda: envelope(atoms, 1.5, 1.6, .65),
        "density": lambda: load_map(density, dict(stride=1, isovalue=.65)).density[:2],
    }
    results = {}
    for name, task in tasks.items():
        digest = fingerprint(task())  # One warm-up. Hashing stays outside the timing.
        times = []
        for _ in range(repeat):
            start = perf_counter()
            result = task()
            times.append((perf_counter() - start) * 1000)
            del result
        results[name] = dict(median_ms=round(median(times), 3), sha256=digest)
    return dict(backend=backend_name(), repeat=repeat, results=results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeat", default=9, type=int)
    options = parser.parse_args()
    if options.repeat < 1:
        parser.error("Choose a positive repetition count.")
    print(json.dumps(benchmark(options.repeat), indent=2))
