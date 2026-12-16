# Brady Johnston project reconstructions

The two supplied playlist IDs resolve to **Molecular Nodes** (7 entries) and **Blender for Biochemists** (8 entries). Four tutorials appear in both. The seventh Molecular Nodes entry is a film essay uploaded by hbomberguy. That leaves ten distinct Johnston tutorials. The inventory records the order, uploader, source URL, published chapters when present and a digest of each description. The research used watch-page metadata, the author's public Geometry Nodes library and deposited coordinates. [Molecular Nodes playlist](https://www.youtube.com/playlist?list=PLQyfz7398elUYMdeaSYVAcXffzlSIzuSw) · [Blender for Biochemists playlist](https://www.youtube.com/playlist?list=PLQyfz7398elUxrY_5NbqvN0ve7hqlz_mW) · [Machine-readable inventory](playlists.json)

## From lessons to Blender projects

| Lesson or shared project | Reproduction and transfer to MOLVIZ |
|---|---|
| Getting Started, Intro to Blender, Fundamentals of 3D | Imported coordinate models, set up a camera and materials, and rendered the selected protein and its bound ligand. These steps supply the common scene used by the four recipes. |
| Selecting Atoms | Combined protein membership, ligand distance and side-chain atom selection. With myoglobin (1MBO), 20 residues qualify within 4.5 Å of a ligand heavy atom. They contribute 92 side-chain heavy atoms to **Side-chain neighborhood**. |
| Animation Proteins | Evaluated the historical frame node on two deposited ubiquitin models. Each contains 76 Cα positions. At parameters 0, 0.5 and 0.99, maximum absolute coordinate error against linear interpolation was under 0.000009 Å. **Deposited conformers** shows discrete submitted models together in a still. |
| Animated COVID Spike | Reproduced the trajectory-to-geometry operation using the public 98-frame adenylate kinase PSF/DCD fixture. MDAnalysis transferred 214 Cα positions at frames 0, 24, 48, 72 and 97 into one rendered scene. Maximum PDB round-trip error was 0.00050 Å. The fixture supplies a different molecule and motion. [MDAnalysis test data](https://github.com/MDAnalysis/mdanalysis/tree/release-2.9.0/testsuite/MDAnalysisTests/data) |
| Constructing a Virus | Applied the ten deposited 5WKD BIOMT operators to its seven-residue chain A in Blender. This exercises the assembly transformation on a peptide and yields 70 transformed Cα positions. [5WKD](https://www.rcsb.org/structure/5WKD) |
| Making (Procedural) Membranes | Instanced the author's procedural lipids on a grid with the bilayer node. Doubling its Width input increased the measured Z extent from 4.322 to 8.602 Blender units. Two renders under the same camera and lighting differed at 1,529 silhouette pixels (240 × 180, alpha difference above 0.15). **Schematic lipid bilayer** reproduces the two opposing leaflets with inward-facing tails. |
| Making DNA with Geometry Nodes, DNA in Molecular Nodes | The first lesson's published chapters cover strand rotation, the double helix, backbone, bases and controls. Evaluating the author's duplex node gave 11 points per rail. A half-unwind moved points by up to 1.457 Blender units. The coordinate-based **DNA base rails** draws the imported sugar positions and base rings. The 1LMB complex yielded 40 bases on two strands. |

The historical node file comes from MolecularNodes v0.13. Its SHA-256 is `a9fbe11028a4f0a4fec689fd2eaead50d8bb2b9fd811a44e1f72511f70ad5868`. It provides executable examples of the author's techniques. The version used during filming is unverified. The four light-background recipes use MOLVIZ materials, widths and lighting. They work offline with editable Blender geometry. The animation and assembly exercises are reproducible research scripts. Studio exports stills, and its structure picker accepts PDB and mmCIF coordinates. [Versioned node library](https://github.com/BradyAJohnston/MolecularNodes/tree/v0.13) · [Author's workshop](https://bradyajohnston.github.io/230622-blender-workshop/molecular-nodes.html) · [Desktop recipe guide](../../docs/guides/DESKTOP.md#brady-johnston-projects)

## Repeat the measurements

Run the following from the project root. The metadata reader requests the playlist and watch pages. For a previously saved set of pages, add `--html-dir DIRECTORY` with files named after the playlist or video ID and ending in `.html`.

```bash
work=$(mktemp -d)
.conda/molviz/bin/python research/brady_johnston/index.py --out "$work/playlists.json"
curl -fL https://raw.githubusercontent.com/BradyAJohnston/MolecularNodes/v0.13/molecular_nodes_append_file.blend -o "$work/nodes.blend"
.tools/blender-5.3.0-linux-x64/blender -b --factory-startup --disable-autoexec \
  --python-exit-code 1 --python research/brady_johnston/native_controls.py -- "$work/nodes.blend"
```

For the trajectory transfer, use an isolated dependency directory and the versioned MDAnalysis fixture.

```bash
data_url=https://raw.githubusercontent.com/MDAnalysis/mdanalysis/release-2.9.0/testsuite/MDAnalysisTests/data
curl -fL "$data_url/adk.psf" -o "$work/adk.psf"
curl -fL "$data_url/adk_dims.dcd" -o "$work/adk_dims.dcd"
.conda/molviz/bin/python -m pip install --target "$work/mddeps" 'MDAnalysis==2.9.0' 'numpy<2.3'
PYTHONPATH="$work/mddeps" .conda/molviz/bin/python research/brady_johnston/trajectory.py \
  "$work/adk.psf" "$work/adk_dims.dcd"
```

Run `molviz eval --suite briefs_v1 --out "$work/scenes.json"` to rebuild the shipped recipes. For each Brady project the evaluation reopens its scene, checks the selected coordinates or procedural counts, and renders again with the project geometry hidden. Pixels changed in all four comparisons with the same camera and lights. Research renders are temporary.
