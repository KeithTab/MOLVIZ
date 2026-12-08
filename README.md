<div align="center">

<img src="packaging/appimage/org.molviz.studio.svg" width="72" height="72" alt="">

# MOLVIZ Studio

**Compose a molecular figure in 3D. Render that exact view in Blender.**

[Download for Linux x86_64][appimage] · [Release notes][release] · [Desktop guide](docs/DESKTOP.md) · [CLI reference](docs/CLI.md)

</div>

![MOLVIZ Studio showing myoglobin in the interactive viewport, with the camera inspector and preset library open](docs/studio.png)

MOLVIZ Studio turns PDB and mmCIF coordinates or an MRC density map into an editable Blender scene. Position a structure by hand, choose a visual preset, and export a figure together with the recipe and input provenance. The desktop runs locally and includes Blender 5.3.

## Model services in 0.11.0

In **Brief planner → Model services**, select a provider, enter your key, and open **Model ID** to read the models available to that account. [Desktop guide](docs/DESKTOP.md)

Choose **Follow newest dated model** to resolve the latest creation date on each run when the provider supplies dates. The run log records the model ID actually used. You can also pin an ID or use a provider's rolling alias.

## Make your first figure

1. **Open Studio.** Download the 615 MiB AppImage and double-click it in a graphical Linux session or WSLg. If a transfer clears the executable bit, enable **Allow executing file as program** in the file properties. [Download v0.11.0][appimage]
2. **Compose the view.** Studio opens with the bundled myoglobin structure, **1MBO**. Drag to orbit, right-drag to pan, scroll to zoom, and double-click an atom to center it. To use your own coordinates, choose **Import structure**.
3. **Render.** Choose a preset, keep **Composition → Interactive 3D view** selected, then click **Render preview** or **Render figure**. Run history gives you the PNG, editable `.blend` scene, effective recipe and input hash.

The AppImage includes Python, the webview, Blender and the offline structures. It targets Linux x86_64 with glibc 2.35 or later. On systems without FUSE it extracts itself on first launch and reuses that copy. Allow about 2 GiB of temporary space. [System requirements](docs/DESKTOP.md#standalone-linux-executable)

## Choose a visual language

| Chain assembly · 1LZH | Ligand pocket · 1MBO | Model density · 1MBO |
|:---:|:---:|:---:|
| ![Two protein chains in contrasting colors](eval/golden/figure_chains_v1.png) | ![Myoglobin with an element-colored heme ligand](eval/golden/pocket_cpk_v1.png) | ![Isosurface of the illustrative myoglobin density grid](eval/golden/density_model_v1.png) |

The gallery contains **19 presets in three independent libraries**. You can change presets after composing a coordinate structure. Ligand-focused presets keep their visual style on ligand-free proteins and can focus a close-up on a central residue.

| Library | Presets | What you can make |
|---|---:|---|
| Basic modeling | 9 | Chain and sequence figures, secondary structure, ligand pockets, molecular surfaces and density contours |
| Luminous Lab studies | 6 | Journal covers, site close-ups, transparent outlined plates, contact shadows and sectional views |
| Brady Johnston studies | 4 | Side-chain neighborhoods, deposited conformers, schematic lipid bilayers and DNA base rails |

The tutorial studies document which techniques were reproduced and how their controls were checked. The illustrative density above was generated from Cα positions. [Luminous Lab studies](research/luminous_lab/README.md) · [Brady Johnston studies](research/brady_johnston/README.md) · [Structure and map sources](assets/SOURCES.md)

## Reproduce a render from the command line

Run this from the directory containing the downloaded AppImage. It renders the bundled 1MBO structure with the ligand-pocket preset into a new output directory.

```bash
./MOLVIZ-Studio-0.11.0-linux-x86_64.AppImage --cli render \
  --recipe pocket_cpk_v1 --pdb 1MBO --out figures/myoglobin
```

Open `scene.blend` to edit the geometry, lighting and camera. Use `scene.json` to inspect what the compiler rendered and `provenance.json` to identify the input by SHA-256. Add `--preview` for a smaller image. [Render options and outputs](docs/CLI.md)

## Planning, review and evaluation

- **Brief planner.** Describe a figure in English or Chinese. The default planner selects a recipe locally. In **Model services**, choose a model and endpoint for each role from the dropdowns, or enter your own. [Desktop model settings](docs/DESKTOP.md#files-and-model-settings)
- **Method mining.** Turn a tutorial method note into a candidate recipe, render it, and trace its parameters back to the source text. [Example method note](docs/tutorials/IMPORT_METHOD.md)
- **Evaluation.** Reopen rendered scenes, check the molecular geometry and camera, compare reference images, and record visual assessments. [Evaluation rubric](eval/RUBRIC.md)

## Develop locally

From a checkout with Miniforge on `PATH`, install the locked Linux development environment and run the host tests.

```bash
bash setup.sh
.conda/molviz/bin/python -m pytest -q
```

The root Python modules implement the scene compiler. `desktop/` hosts Tauri and the bundled frontend, `studio/src/` contains the React interface, and `packaging/` builds the Linux AppImage. [Architecture](docs/DESIGN.md) · [Build the AppImage](docs/DESKTOP.md#verify-or-build) · [Changelog](CHANGELOG.md)

[appimage]: https://github.com/KeithTab/MOLVIZ/releases/download/v0.11.0/MOLVIZ-Studio-0.11.0-linux-x86_64.AppImage
[release]: https://github.com/KeithTab/MOLVIZ/releases/tag/v0.11.0
