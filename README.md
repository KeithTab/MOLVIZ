<div align="center">

<img src="packaging/appimage/org.molviz.studio.svg" width="72" height="72" alt="">

# MOLVIZ Studio

**Compose a molecular figure in 3D. Render that view in Blender.**

[Download Studio][appimage] · [Download Lite][lite] · [What's new in v0.13.0][release] · [Desktop guide](docs/DESKTOP.md) · [CLI reference](docs/CLI.md)

</div>

![MOLVIZ Studio showing myoglobin in the interactive viewport, with the camera inspector and preset library open](docs/studio.png)

MOLVIZ Studio turns PDB and mmCIF coordinates or an MRC density map into an editable Blender scene. Frame a structure by hand, choose a preset or design a new look, and export the figure with its recipe and input provenance. Both Linux editions run locally. The standalone build includes Blender 5.3, while Lite reuses an installed copy.

## A closer look at the workspace

Use the top bar to switch workflows. **Focus mode** expands the interactive structure while you position the camera. Press **Esc** to return to the inspector and preset library. **Browse all** searches the 19 presets by name, collection or series.

Pick an output size in **Inspector → Render settings**. The frame follows the aspect ratio. After rendering, **Figure** shows the actual PNG dimensions and **Run output** opens the files and console log.

## Style lab

**Render studio → Style lab → New composition** starts from your input coordinates. Write a short brief, choose a reference illustration, or build the design by hand. The local workflow needs no model account.

| Design | Inspect |
|---|---|
| Sweep a custom cross-section along a chosen stretch of backbone | Check the source atoms, geometry and measured distances for each layer |
| Link procedural textures, shading and color nodes | Open the generated material trees directly in Blender |
| Transfer a reference palette, surface finish and light balance | Compare the reference and rendered preview side by side |
| Save a reusable recipe and a Blender design program | Replay the selected layers, materials and lights in the matching scene |

![Style lab showing a new protein design with a local reference and editable layers](docs/style-lab.png)

[Follow the Style lab walkthrough](docs/COMPOSITION.md) · [Read the changes](CHANGELOG.md) · [Build the executable](docs/DESKTOP.md#verify-or-build)

## Choose a Linux build

| Download for Linux x86_64 · v0.13.0 | Blender requirement | AppImage size |
|---|---|---:|
| [**Studio AppImage**][appimage] | Includes Blender 5.3.0 | 463.2 MiB |
| [**Studio Lite AppImage**][lite] | Requires a local Blender 5.3 for rendering and opening scenes | 97.8 MiB |

Both builds include the same desktop, C++ geometry engine, 19 presets, offline examples, map reader and CLI. To choose an existing Blender installation in Lite, open **Workspace settings → Blender executable**.

[SHA-256 checksums][checksums] · [All release files][release] · [Installation details](docs/DESKTOP.md#standalone-linux-executable) · [Performance measurements](docs/PERFORMANCE.md)

## Make your first figure

1. **Open Studio.** Download one AppImage from the table above. In its file properties, enable **Allow executing file as program**, then double-click it from a graphical Linux session or WSLg.
2. **Compose the view.** Studio opens with the bundled myoglobin structure, **1MBO**. Drag to orbit, right-drag to pan, scroll to zoom, and double-click an atom to center it. To use your own coordinates, choose **Import structure**.
3. **Render.** Choose a preset or use **Style lab**. Keep **Camera → Interactive 3D view** selected, then click **Render preview** or **Render figure**. Run history gives you the PNG, editable `.blend` scene, effective recipe and input hash.

The AppImages target Linux x86_64 with glibc 2.35 or later. On systems without FUSE they extract on first launch and reuse that copy. Allow 512 MiB of temporary space for Lite or 1.5 GiB for Studio.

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

From the directory containing the 0.13.0 AppImage, compose a figure with a short brief and render it using the bundled coordinates.

```bash
studio=./MOLVIZ-Studio-0.13.0-linux-x86_64.AppImage
"$studio" --cli compose --pdb 1MBO --brief "Teal ribbon, pocket and ligand distances" \
  --out figures/myoglobin.json
"$studio" --cli render --recipe figures/myoglobin.json --pdb 1MBO --out figures/myoglobin
```

Open `scene.blend` to edit the geometry, lighting and camera. Use `scene.json` to inspect what the compiler rendered and `provenance.json` to identify the input by SHA-256. Add `--preview` for a smaller image. [Render options and outputs](docs/CLI.md)

## Planning, review and evaluation

- **Brief planner.** Describe a figure in English or Chinese. Search presets or choose **Free composition** for an independent design. The latter can compare a reference to up to three previews. Local mode works offline with bundled inputs.
- **Model services.** Choose a planner and an optional image critic. Pin a model ID or follow the newest dated entry available to your account. Sharing a reference thumbnail is a separate choice. [Desktop model settings](docs/DESKTOP.md#files-and-model-settings)
- **Method mining.** Turn a tutorial method note into a candidate recipe, render it, and trace its parameters back to the source text. [Example method note](docs/tutorials/IMPORT_METHOD.md)
- **Evaluation.** Reopen rendered scenes, check the molecular geometry and camera, compare reference images, and record visual assessments. [Evaluation rubric](eval/RUBRIC.md)

## Develop locally

From a checkout with Miniforge on `PATH`, install the locked Linux development environment and run the host tests.

```bash
bash setup.sh
.conda/molviz/bin/python -m pytest -q
```

The root Python modules implement the scene compiler. `geometry/` contains its Python reference implementation and the optional C++17 kernels shared with Blender. `desktop/` hosts Tauri and the bundled frontend, `studio/src/` contains the React interface, and `packaging/` builds the Linux AppImage. [Architecture](docs/DESIGN.md) · [Build the AppImage](docs/DESKTOP.md#verify-or-build) · [Changelog](CHANGELOG.md)

[appimage]: https://github.com/KeithTab/MOLVIZ/releases/download/v0.13.0/MOLVIZ-Studio-0.13.0-linux-x86_64.AppImage
[lite]: https://github.com/KeithTab/MOLVIZ/releases/download/v0.13.0/MOLVIZ-Studio-Lite-0.13.0-linux-x86_64.AppImage
[checksums]: https://github.com/KeithTab/MOLVIZ/releases/download/v0.13.0/SHA256SUMS
[release]: https://github.com/KeithTab/MOLVIZ/releases/tag/v0.13.0
