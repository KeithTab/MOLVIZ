<div align="center">

<img src="packaging/appimage/org.molviz.studio.svg" width="64" height="64" alt="">

# MOLVIZ AI Studio

**Frame a molecule in 3D. Borrow the colors and light of a reference. Keep an editable Blender scene.**

[**Download Studio 1.5.0**](https://github.com/KeithTab/MOLVIZ/releases/download/v1.5.0/MOLVIZ-Studio-1.5.0-linux-x86_64.AppImage) · [**Studio Lite**](https://github.com/KeithTab/MOLVIZ/releases/download/v1.5.0/MOLVIZ-Studio-Lite-1.5.0-linux-x86_64.AppImage) · [SHA-256](https://github.com/KeithTab/MOLVIZ/releases/download/v1.5.0/SHA256SUMS) · [Release notes](https://github.com/KeithTab/MOLVIZ/releases/tag/v1.5.0)

Linux x86-64 &nbsp; / &nbsp; Blender 5.3 &nbsp; / &nbsp; Cycles on GPU or CPU

</div>

![A myoglobin cutaway, a DNA backbone with colored bases and a caffeine ball-and-stick model](docs/images/quick-modeling.png)

[First figure](docs/guides/USER_GUIDE.md) · [Illustrated PDF](docs/guides/USER_GUIDE.pdf) · [Linux setup](docs/guides/DESKTOP.md) · [CLI](docs/guides/CLI.md) · [MCP](docs/guides/MCP.md) · [Changes](CHANGELOG.md)

## Start with one figure

Choose **Studio** for the self-contained AppImage or **Lite** if Blender 5.3 is already installed. [Verify the download and enable execution](docs/guides/DESKTOP.md#standalone-linux-executable), then open the AppImage. Quick works offline with local inputs and needs no API key. You can also [run from source](docs/guides/DESKTOP.md#run-from-source).

![The AI Studio workspace with the bundled myoglobin structure](docs/images/studio.png)

1. Try the bundled myoglobin or select **Import structure** for PDB, mmCIF, 3D MOL/SDF or MRC/MAP files.
2. Drag to orbit and scroll to zoom. **Lock 3D camera** turns on when you adjust the view.
3. Optionally add up to three reference images or crops. For a first attempt, try just **Colors** and **Lighting**.
4. In **Quick**, keep **Review before export** on and choose **Create local preview**.
5. Inspect the framing, select the version you like and click **Export v01**. Reopen it later from **Projects**.

## Choose who designs the scene

| Design | Use it for | What runs |
| --- | --- | --- |
| **Quick** | A local first pass or a fresh look on saved coordinates | Studio measures references and writes Blender Python locally. No model account is needed. |
| **Model** | A written design brief, custom geometry or optional visual feedback | A configured service writes the program. Studio checks it and runs Blender locally. |
| **MCP** | Directing a project from Codex or another connected client | You prepare one project and decide whether to share reduced images and authorize export. |

All three share the same input, camera, preview and export workflow. A network connection is needed for uncached accessions and remote services. Review the [data sharing controls](docs/guides/AI_STUDIO.md#what-leaves-the-computer) before using a provider.

![A local protein and DNA preview with a locked view and sampled colors](docs/images/study.png)

*The 1LMB protein–DNA complex in a low-sample Quick preview. The interactive guide and the Cycles render use the same view, with different geometry and materials.*

## Model the structure in Quick

Try **Cutaway** on `1MBO` to see a section through its envelope, or **Beaded trace** on `1LMB` to follow the protein and DNA backbones. Import a [3D MOL or SDF](docs/guides/USER_GUIDE.md#model-a-small-molecule) for **Ball & stick** or **Space filling**. Explicitly assigned reference colors take priority. [See how these representations work](docs/guides/AI_STUDIO.md#read-the-geometry).

## Run a local preview from the terminal

From the directory containing the executable, use a new output folder for each run.

```bash
studio=./MOLVIZ-Studio-1.5.0-linux-x86_64.AppImage
"$studio" --cli ai --quick --input 1AKI.cif --preview-only --out ./lysozyme
```

Inspect `lysozyme/v01/render.png`. Then follow the [export example](docs/guides/CLI.md#review-and-export) to create the full-resolution files.

## Moving from 1.3.1

AI Studio now opens directly. The separate recipe editor, preset browser, batch, mining and evaluation workflows were retired. **Projects** shows AI Studio work in the selected workspace. Older projects stay on disk. Use [Studio 1.3.1](https://github.com/KeithTab/MOLVIZ/releases/tag/v1.3.1) to reopen a recipe or run a retired command. See [migration notes](docs/guides/DESKTOP.md#moving-from-131).

[Documentation](docs/README.md) · [Scene design handbook](docs/guides/AI_STUDIO.md) · [Architecture](docs/architecture/DESIGN.md) · [Verification](docs/development/STUDIO_VALIDATION.md) · [Coordinate sources](src/molviz/resources/structures/SOURCES.md)
