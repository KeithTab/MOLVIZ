<div align="center">

<img src="packaging/appimage/org.molviz.studio.svg" width="72" height="72" alt="">

# MOLVIZ Studio

**Turn a molecular structure and a reference image into an editable Blender scene.**

[**Download Studio 1.3.1 for Linux**][appimage] · [**Studio Lite**][lite] · [Checksums][checksums] · [Quick study](docs/guides/AI_STUDIO.md#quick-study) · [Illustrated manual](docs/guides/AI_STUDIO.pdf) · [Validation](docs/development/STUDIO_VALIDATION.md)

[Release notes · v1.3.1][release] · [Documentation](docs/README.md) · [Desktop](docs/guides/DESKTOP.md) · [AI Studio](docs/guides/AI_STUDIO.md) · [Codex & MCP](docs/guides/MCP.md) · [CLI](docs/guides/CLI.md) · [What’s new](CHANGELOG.md)

</div>

![An editable local surface study rendered from the selected coordinates and reference colors](docs/images/ai-quick.png)

Open PDB, mmCIF or density data on Linux. Position the camera in 3D, add an image and review a local preview before rendering the final PNG and Blender project. **Quick** works offline with your own files. **Model** and **MCP** let an agent author the Blender Python when you want more control.

| Workspace | How you work | What you can keep |
|---|---|---|
| [Local Studio](docs/guides/DESKTOP.md#compose-a-figure-in-3d) | Frame the structure, choose a preset or build layers and shaders in Style lab. Works offline. | The figure, scene, validated recipe and input provenance |
| [AI Studio](docs/guides/AI_STUDIO.md) | Choose Quick, Model or MCP. Compose a view, sample a reference and edit a version. | PNG, Blender project, version history, scripts and scene checks |
| **Library** | Search jobs, star a version and reopen it to refine, render or apply its script to another input. | Project files and local favorites |

**Tools** opens [Batch studies](docs/guides/AI_STUDIO.md#batch-studies), Brief planner, Method mining and Evaluation. The gear opens Workspace settings.

## A closer look at the workspace

![MOLVIZ Studio showing myoglobin in the interactive viewport, with the camera inspector and preset library open](docs/images/studio.png)

Drag either divider to resize a panel, or fold it away. **Focus mode** expands the interactive structure while you position the camera. Press **Esc** to return to the inspector and preset library. **Browse all** searches the 19 presets by name, collection or series.

Pick an output size in **Inspector → Render settings**. The frame follows the aspect ratio. After rendering, **Figure** shows the actual PNG dimensions and **Run output** opens the files and console log.

## AI Studio

1. **Frame the structure.** Choose **AI Studio → Quick**. Select a suggested view or move the camera yourself. A manual edit locks the angle, roll, center, zoom and lens for Blender.
2. **Choose an image.** Use the whole picture or drag over a region. Pick which colors, finish, lighting and framing to transfer. Assign another region to a different chain or try **Illustrated edges** for a flatter finish.
3. **Inspect the preview.** Click **Create local preview**. Check a native-resolution detail, compare the reference, or click a surface to change its color in a new local project.
4. **Choose a version.** Export the scene you prefer. You can reopen it from Library, try another representation on the archived input or send a selected version to an agent for further work.

![Sampling part of a reference and choosing its role](docs/images/ai-reference.png)

**Need a custom figure?** Choose **Model** and describe it to your planner. Choose a reasoning effort where supported. With image review enabled, the critic can examine composition, appearance and detail across successive renders. Preview sharing and reference sharing each require an explicit choice. [Model setup and privacy](docs/guides/AI_STUDIO.md#what-leaves-the-computer).

**Already use Codex?** Choose **MCP → Prepare project**. Start a project-specific Codex session or copy instructions into your connected client. The [13 tools](docs/guides/MCP.md#tool-sequence) cover structure inspection, camera choices, validation, previews, comparisons and reviewed export.

**Working with several inputs?** Choose **Tools → Batch studies**. Select up to 64 local files. Each structure gets an independent camera, preview and editable scene. Inspect the results individually. [See what the checks can establish](docs/development/STUDIO_VALIDATION.md).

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

Download one AppImage and the [SHA-256 checksums][checksums] from [v1.3.1][release]. Both editions include the 3D viewport, 19 Local Studio presets, offline examples, native geometry, AI Studio, the MCP server and the CLI.

| Linux x86_64 | Size | Choose this edition if… |
|---|---:|---|
| [**Studio**][appimage] | 468.13 MiB | You want a single executable with Blender 5.3.0 included. |
| [**Studio Lite**][lite] | 102.13 MiB | You have [Blender 5.3](docs/guides/DESKTOP.md#studio-lite) installed. |

From the folder containing the downloads, run the following for Studio. For Lite, use `MOLVIZ-Studio-Lite-1.3.1-linux-x86_64.AppImage` on the first line.

```bash
studio=./MOLVIZ-Studio-1.3.1-linux-x86_64.AppImage
sha256sum --check --ignore-missing SHA256SUMS
chmod +x "$studio"
"$studio"
```

Both studios render locally. AI Studio requires Linux Bubblewrap and a host that permits its use. The AppImages bundle the helper. [Installation details](docs/guides/DESKTOP.md#standalone-linux-executable) · [Performance measurements](docs/development/PERFORMANCE.md)

## Make your first figure

1. **Open Studio.** Double-click the executable from a Linux desktop or WSLg. The bundled myoglobin structure, **1MBO**, is ready to use. Choose **Import structure** for your own data.
2. **Frame the view.** Choose **AI Studio → Quick**. Drag to orbit, right-drag to pan and scroll to zoom. Adjusting the camera locks your view for Blender. Add a reference if you have one.
3. **Review and export.** Click **Create local preview**. Inspect the result and export the version you prefer. Open **Library** to find the PNG, editable `.blend` scene and Blender Python program.

For a preset figure, use **Local Studio**, choose a preset and click **Render preview**. Keep **Camera → Interactive 3D view** selected to match the viewport.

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
studio=./MOLVIZ-Studio-1.3.1-linux-x86_64.AppImage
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

[appimage]: https://github.com/KeithTab/MOLVIZ/releases/download/v1.3.1/MOLVIZ-Studio-1.3.1-linux-x86_64.AppImage
[lite]: https://github.com/KeithTab/MOLVIZ/releases/download/v1.3.1/MOLVIZ-Studio-Lite-1.3.1-linux-x86_64.AppImage
[checksums]: https://github.com/KeithTab/MOLVIZ/releases/download/v1.3.1/SHA256SUMS
[release]: https://github.com/KeithTab/MOLVIZ/releases/tag/v1.3.1
