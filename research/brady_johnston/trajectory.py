"""Use MDAnalysis to transfer five sampled adenylate kinase trajectory frames into a still."""

import argparse
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import MDAnalysis as mda
import numpy as np

ROOT = Path(__file__).resolve().parents[2]


def reproduce(topology, trajectory):
    universe = mda.Universe(str(topology), str(trajectory))
    ca = universe.select_atoms("protein and name CA")
    frames = np.linspace(0, len(universe.trajectory) - 1, 5, dtype=int)
    if len(set(frames)) < 5 or not len(ca):
        raise ValueError(
            "The control requires five distinct frames and at least one protein C-alpha."
        )
    with TemporaryDirectory() as folder:
        work = Path(folder)
        path = work / "sampled.pdb"
        samples = []
        with mda.Writer(str(path), n_atoms=len(ca), multiframe=True) as writer:
            for i in frames:
                universe.trajectory[int(i)]
                samples.append(ca.positions.copy())
                writer.write(ca)
        back = mda.Universe(str(path))
        error = max(
            float(np.max(np.abs(ts.positions - sample)))
            for ts, sample in zip(back.trajectory, samples, strict=True)
        )
        subprocess.run(
            [
                sys.executable,
                str(ROOT / "src/molviz/cli.py"),
                "render",
                "--recipe",
                "bj_ensemble_v1",
                "--pdb",
                str(path),
                "--out",
                str(work / "export"),
                "--preview",
                "--device",
                "cpu",
            ],
            check=True,
        )
        manifest = json.loads((work / "export/scene.json").read_text())
        counts = manifest["checks"]["project"]["alternate_ca_counts"]
        assert error < 0.001 and list(counts.values()) == [len(ca)] * 4
        return dict(
            total_frames=len(universe.trajectory),
            frame_indices=frames.tolist(),
            ca_per_frame=len(ca),
            pdb_roundtrip_max_error_angstrom=error,
            largest_endpoint_displacement_angstrom=float(
                np.linalg.norm(samples[-1] - samples[0], axis=1).max()
            ),
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("topology", type=Path)
    parser.add_argument("trajectory", type=Path)
    args = parser.parse_args()
    print(json.dumps(reproduce(args.topology, args.trajectory), indent=2))
