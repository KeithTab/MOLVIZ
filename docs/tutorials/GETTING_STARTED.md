# Brady Johnston coordinate import study

1. **Collect.** Reviewed the author's video description and companion written tutorial. They describe bringing deposited atoms into Blender and changing the resulting representation. [Getting Started](https://www.youtube.com/watch?v=CvmFaRVmZRU) · [Fetch from the PDB](https://bradyajohnston.github.io/MolecularNodes/tutorials/importing.html)
2. **Map.** Map accession lookup, cached coordinates, choice of representation, rendered view and style changes to the host resolver, data, represent and render modules.
3. **Filter.** Retain deposited molecular coordinates and procedural styling. Scene construction uses core Blender APIs.
4. **Rebuild.** Compile hero_v1 on 1MBO, then use the identical recipe with 1ORC. Refit the camera from the selected geometry.
5. **Verify.** Inspected the folded 153-residue and 64-residue examples. The second structure changes the silhouette without camera clipping. The input SHA-256 identifies the original coordinates.
6. **Freeze.** hero_v1.json records the source and the input-independent camera, seed and material settings.
7. **Reuse.** The resolver, conformer selection and Cα sweep are shared with the other ribbon and cartoon presets.
8. **Deliver.** Run `molviz render --recipe hero_v1 --out out/library/hero_v1` from the project root. Open the exported `scene.blend` and compare the image with the [reviewed reference](../../src/molviz/evaluation/golden/hero_v1.png). For a second example, add `--pdb 1ORC` and choose a new output directory.
