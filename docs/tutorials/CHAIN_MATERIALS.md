# Brady Johnston chain material study

1. **Collect.** The author describes assigning a separate material to each protein chain. [Materials in Molecular Nodes](https://www.youtube.com/watch?v=dqdwS-TvsnM)
2. **Map.** Use the selected author chain ID to index the protein palette once per connected trace.
3. **Filter.** Keep the two deposited 1LZH chains and their relative positions. The original coordinates are a Cα-only representation of hen lysozyme.
4. **Rebuild.** Assign blue #23678B to chain A and amber #CF813B to chain B with the journal lighting preset.
5. **Inspect.** The first view with 65° roll left the pair steeply diagonal. At 118° the chains read left to right and both fit inside the image. The central contact is visible.
6. **Freeze.** figure_chains_v1 records the view direction, roll, palette and source link.
7. **Reuse.** Any protein cartoon can select chain coloring. Camera roll rotates the image axes and the camera-fit calculation together.
8. **Deliver.** Run `molviz render --recipe figure_chains_v1 --out out/library/figure_chains_v1` from the project root. Open the exported `scene.blend` and compare the image with the [reviewed reference](../../src/molviz/evaluation/golden/figure_chains_v1.png). Use the two-chain structure to inspect the colors assigned to each chain.
