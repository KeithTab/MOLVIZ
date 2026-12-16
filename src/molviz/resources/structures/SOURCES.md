# Coordinate sources

| Local file | Deposited structure | Local acquisition for this build |
|---|---|---|
| 1MBO.pdb | [1MBO, oxymyoglobin](https://www.rcsb.org/structure/1MBO) | Copied the locally cached PDB file bearing the 1MBO header |
| 1ORC.pdb | [1ORC, Cro repressor mutant](https://www.rcsb.org/structure/1ORC) | Copied the PDB coordinate file in the installed Gemmi 0.7.5 test data |
| 1D3Z.pdb | [1D3Z, ubiquitin NMR ensemble](https://www.rcsb.org/structure/1D3Z) | RCSB PDB download. SHA-256 `21099cb88231455fdfab4095dddfadcc85cc4213e105cf5f9cfff2ca21993378` |
| 1LMB.pdb | [1LMB, lambda repressor–operator complex](https://www.rcsb.org/structure/1LMB) | RCSB PDB download. SHA-256 `a61e5ae05fe2c588dc4c86943774f90b6610313cea8040e1b0189dc5c0548257` |

The deposited coordinates are available under CC0. Input SHA-256 values in each exported provenance manifest identify the precise local bytes. The application builds its own geometry and materials. [RCSB PDB usage policy](https://www.rcsb.org/pages/usage-policy)

The held-out review set uses deposited hen egg-white lysozyme coordinates [1LZH](https://www.rcsb.org/structure/1LZH) (two Cα-only chains) and [1AKI](https://www.rcsb.org/structure/1AKI) (mmCIF), and the seven-residue peptide [5WKD](https://www.rcsb.org/structure/5WKD). The local copies came from the Gemmi 0.7.5 and Biotite 1.5.0 test-data caches. 1LZH was decompressed without coordinate edits. The PDB archive's CC0 terms cover the coordinate records.

**myoglobin_model.mrc** is an original procedural test map. Each selected 1MBO Cα contributes a Gaussian of width σ = 2.5 Å on a 2 Å orthogonal grid. The grid extends at least 10 Å beyond the Cα positions. Density values are dimensionless. The resulting surface illustrates the code path for a map without making an experimental density claim. To regenerate it in a writable checkout, run the pinned Blender Python with [the density generator](../../evaluation/make_density_fixture.py).
