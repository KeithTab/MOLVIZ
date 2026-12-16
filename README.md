<div align="center">

<img src="packaging/appimage/org.molviz.studio.svg" width="72" height="72" alt="">

# MOLVIZ Studio

**Turn molecular coordinates into an editable Blender scene.**

[Studio · Blender included][appimage] · [Studio Lite][lite] · [SHA-256 checksums][checksums]

[**Download v1.2.0**][release] · [Documentation](docs/README.md) · [Desktop guide](docs/guides/DESKTOP.md) · [AI Studio](docs/guides/AI_STUDIO.md) · [Illustrated PDF · 1.1](docs/guides/AI_STUDIO.pdf) · [CLI](docs/guides/CLI.md) · [What's new](CHANGELOG.md)

</div>

![MOLVIZ Studio showing myoglobin in the interactive viewport, with the camera inspector and preset library open](docs/images/studio.png)

**MOLVIZ Studio 1.2.0** opens PDB, mmCIF and MRC data in a Linux desktop workspace. Compose a camera in 3D, author a scene and export a PNG with an editable Blender project. Blender runs on your computer in both studios.

| Workspace | How you work | What you can keep |
|---|---|---|
| [Local Studio](docs/guides/DESKTOP.md#compose-a-figure-in-3d) | Frame the structure, choose a preset or build layers and shaders in Style lab. Works offline. | The figure, scene, validated recipe and input provenance |
| [AI Studio](docs/guides/AI_STUDIO.md) | Describe the result to a model. It writes and revises the Blender Python for geometry, materials, lighting and camera. | The figure, scene, editable versions, scripts and request history |
| **Library** | Search jobs, star a version and reopen it to refine, render or apply its script to another input. | Project files and local favorites |

**Tools** opens the recipe-based Brief planner, Method mining and Evaluation. The gear opens Workspace settings.

## A closer look at the workspace

Drag either divider to resize a panel, or fold it away. **Focus mode** expands the interactive structure while you position the camera. Press **Esc** to return to the inspector and preset library. **Browse all** searches the 19 presets by name, collection or series.

Pick an output size in **Inspector → Render settings**. The frame follows the aspect ratio. After rendering, **Figure** shows the actual PNG dimensions and **Run output** opens the files and console log.

## AI Studio

![AI Studio with a 3D coordinate guide and a design brief](docs/images/ai-studio.png)

**Reasoning effort** · Set DeepSeek reasoning to **Off**, **Low**, **High** or **Max**. Save separate defaults for the planner and image critic or change them for one design. The project records which level ran and any token counts the service returned. [Effort and request limits](docs/guides/AI_STUDIO.md#choose-reasoning-effort)

Choose **AI Studio → Set up model**, select a local or hosted planner and describe the figure. Add up to three reference images. Lock the 3D camera to keep your viewpoint, or let the planner compose the scene. Each run has limits on requests, time and preview rounds.

The model starts from molecular data without retrieving a recipe. A Linux worker builds its Python design in Blender. A separate Cycles process renders the scene. Optional visual review can guide further edits. You can compare previews, inspect the code and render a saved version without another model call. If the first build failed after a full script arrived, you can [retry it locally](docs/guides/AI_STUDIO.md#retry-a-failed-design-locally).

Reference pixels and preview sharing each require an explicit choice. The planner receives your brief, source statistics and relevant context. Inspect artistic decisions before using a figure as scientific evidence. [First design](docs/guides/AI_STUDIO.md#first-design) · [Data sharing](docs/guides/AI_STUDIO.md#what-leaves-the-computer) · [Execution and scientific limits](docs/guides/AI_STUDIO.md#execution-boundary-and-scientific-limits)

## Style lab

**Local Studio → Style lab → New composition** starts from your input coordinates. Write a short brief, choose a reference illustration, or build the design by hand. The local workflow needs no model account.

| Design | Inspect |
|---|---|
| Sweep a custom cross-section along a chosen stretch of backbone | Check the source atoms, geometry and measured distances for each layer |
| Link procedural textures, shading and color nodes | Open the generated material trees directly in Blender |
| Transfer a reference palette, surface finish and light balance | Compare the reference and rendered preview side by side |
| Save a reusable recipe and a Blender design program | Replay the selected layers, materials and lights in the matching scene |

![Style lab showing a new protein design with a local reference and editable layers](docs/images/style-lab.png)

[Follow the Style lab walkthrough](docs/guides/COMPOSITION.md) · [Read the changes](CHANGELOG.md) · [Build the executable](docs/guides/DESKTOP.md#verify-or-build)

## Choose a Linux build

Download one AppImage from [MOLVIZ Studio v1.2.0][release]. Both editions include the 3D viewport, 19 presets, C++ geometry kernels, offline examples, density reader and CLI.

| Linux x86_64 | Blender requirement | Download size |
|---|---|---:|
| [**Studio**][appimage] | Includes Blender 5.3.0. Choose this for a first installation. | 463.31 MiB |
| [**Studio Lite**][lite] | Uses an existing Blender 5.3 installation. Set its path in **Workspace settings → Blender executable**. | 97.84 MiB |

To check your download, save [SHA256SUMS][checksums] alongside the AppImage and run `sha256sum --check --ignore-missing SHA256SUMS` in that directory. The downloaded file should be listed as `OK`.

**Local Studio** works offline with bundled inputs. **AI Studio** needs a configured planner for new designs and a Linux host that permits unprivileged Bubblewrap isolation. Saved AI programs can be reused locally. [Installation details](docs/guides/DESKTOP.md#standalone-linux-executable) · [Performance measurements](docs/development/PERFORMANCE.md)

## Make your first figure

1. **Open Studio.** Open the downloaded AppImage’s file properties, enable **Allow executing file as program**, then double-click it from a graphical Linux session or WSLg.
2. **Compose the view.** Studio opens with the bundled myoglobin structure, **1MBO**. Drag to orbit, right-drag to pan, scroll to zoom, and double-click an atom to center it. To use your own coordinates, choose **Import structure**.
3. **Render.** Choose a preset or use **Style lab**. Keep **Camera → Interactive 3D view** selected, then click **Render preview** or **Render figure**. Library gives you the PNG, editable `.blend` scene, effective recipe and input hash.

The AppImages target Linux x86_64 with glibc 2.35 or later. On systems without FUSE they extract on first launch and reuse that copy. Allow 512 MiB of temporary space for Lite or 1.5 GiB for Studio.

## Choose a visual language

| Chain assembly · 1LZH | Ligand pocket · 1MBO | Model density · 1MBO |
|:---:|:---:|:---:|
| ![Two protein chains in contrasting colors](src/molviz/evaluation/golden/figure_chains_v1.png) | ![Myoglobin with an element-colored heme ligand](src/molviz/evaluation/golden/pocket_cpk_v1.png) | ![Isosurface of the illustrative myoglobin density grid](src/molviz/evaluation/golden/density_model_v1.png) |

The gallery contains **19 presets in three independent libraries**. You can change presets after composing a coordinate structure. Ligand-focused presets keep their visual style on ligand-free proteins and can focus a close-up on a central residue.

| Library | Presets | What you can make |
|---|---:|---|
| Basic modeling | 9 | Chain and sequence figures, secondary structure, ligand pockets, molecular surfaces and density contours |
| Luminous Lab studies | 6 | Journal covers, site close-ups, transparent outlined plates, contact shadows and sectional views |
| Brady Johnston studies | 4 | Side-chain neighborhoods, deposited conformers, schematic lipid bilayers and DNA base rails |

The tutorial studies document which techniques were reproduced and how their controls were checked. The illustrative density above was generated from Cα positions. [Luminous Lab studies](research/luminous_lab/README.md) · [Brady Johnston studies](research/brady_johnston/README.md) · [Structure and map sources](src/molviz/resources/structures/SOURCES.md)

## Reproduce a render from the command line

From the download directory, compose a figure with a short brief and render it using the bundled coordinates.

```bash
studio=./MOLVIZ-Studio-1.2.0-linux-x86_64.AppImage
chmod +x "$studio"
"$studio" --cli compose --pdb 1MBO --brief "Teal ribbon, pocket and ligand distances" \
  --out figures/myoglobin.json
"$studio" --cli render --recipe figures/myoglobin.json --pdb 1MBO --out figures/myoglobin
```

Open `scene.blend` to edit the geometry, lighting and camera. Use `scene.json` to inspect what the compiler rendered and `provenance.json` to identify the input by SHA-256. Add `--preview` for a smaller image. [Render options and outputs](docs/guides/CLI.md)

## Planning, review and evaluation

- **Brief planner.** Describe a figure in English or Chinese. Search presets or choose **Free composition** for a new recipe within the compiler's design schema. The latter can compare a reference to up to three previews. Local mode works offline with bundled inputs.
- **Model services.** Choose a planner and an optional image critic. Pin a model ID or follow the newest dated entry available to your account. Sharing a reference thumbnail is a separate choice. [Desktop model settings](docs/guides/DESKTOP.md#files-and-model-settings)
- **Method mining.** Turn a tutorial method note into a candidate recipe, render it, and trace its parameters back to the source text. [Example method note](src/molviz/resources/templates/IMPORT_METHOD.md)
- **Evaluation.** Reopen rendered scenes, check the molecular geometry and camera, compare reference images, and record visual assessments. [Evaluation rubric](src/molviz/evaluation/RUBRIC.md)

## Run from a checkout

Use Linux with Miniforge on `PATH`. The checkout includes the [built desktop interface](src/molviz/desktop/web), so the launcher works without Node.js. Install `bubblewrap` for AI Studio. See [build requirements](docs/guides/DESKTOP.md#verify-or-build) for the native libraries and packaging tools.

```bash
bash setup.sh
.conda/molviz/bin/molviz --version
./MOLVIZ-Studio.sh
```

The [Python package](src/molviz) contains [Local Studio](src/molviz/local_studio), [AI Studio](src/molviz/ai_studio), shared model services and rendering code. The [Linux build tools](packaging) use the compiled interface. The React development sources and developer test suites stay outside the public checkout. Use the [included scene checks](docs/guides/CLI.md#verification) to verify a build.

[Architecture](docs/architecture/DESIGN.md) · [Build an AppImage](docs/guides/DESKTOP.md#verify-or-build) · [Release notes](CHANGELOG.md)

[appimage]: https://github.com/KeithTab/MOLVIZ/releases/download/v1.2.0/MOLVIZ-Studio-1.2.0-linux-x86_64.AppImage
[lite]: https://github.com/KeithTab/MOLVIZ/releases/download/v1.2.0/MOLVIZ-Studio-Lite-1.2.0-linux-x86_64.AppImage
[checksums]: https://github.com/KeithTab/MOLVIZ/releases/download/v1.2.0/SHA256SUMS
[release]: https://github.com/KeithTab/MOLVIZ/releases/tag/v1.2.0
