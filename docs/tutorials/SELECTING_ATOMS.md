# Brady Johnston atom-selection study

1. **Collect.** The author's description explains combining selection predicates to style a subset of molecular atoms. [Selecting Atoms](https://www.youtube.com/watch?v=ruzrQ6uKvDQ)
2. **Map.** Translate the selection method to a conjunction over model, chain, alternate location, hetero record and residue name. Retain atom serials through mesh construction.
3. **Filter.** Use only the selected HEM and its surrounding protein. Derive ligand connections from deposited records.
4. **Rebuild.** On 1MBO, pocket_cpk_v1 selects HEM, batches spheres by element and draws the recorded connectivity with a protein cartoon on a light background.
5. **Verify.** The validator compared the 43 heme atom centers and the set of ligand edges to the source. The image shows the ligand near the left side of the fold.
6. **Freeze.** pocket_cpk_v1.json records the video method and uses automatic ligand selection. The exported scene manifest records the resolved name and atom serial.
7. **Reuse.** The journal cover and macro recipes can recolor the selected carbon atoms. The residue callout uses the same ligand selector.
8. **Deliver.** Run `molviz render --recipe pocket_cpk_v1 --out out/library/pocket_cpk_v1` from the project root. Open the exported `scene.blend` and compare the image with the [reviewed reference](../../src/molviz/evaluation/golden/pocket_cpk_v1.png). Inspect the deposited ligand alongside its protein context.
