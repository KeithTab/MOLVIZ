# MOLVIZ Studio

MOLVIZ Studio on Linux uses Tauri 2 through PyTauri, React, Radix Themes and Three.js. It opens on the editable viewpoint of the bundled myoglobin structure. The sidebar switches between the render studio, planner, mining, evaluation and run history. The Figure tab displays the image from a completed Blender job.

![MOLVIZ Studio render workspace](studio.png)

## Standalone Linux executable

Download the 0.11.0 AppImage and open it from a Linux file manager or a WSLg graphical session. [Linux release](https://github.com/KeithTab/MOLVIZ/releases/tag/v0.11.0) The single executable contains CPython 3.12, NumPy, Tauri, GTK 3, WebKitGTK 4.1, Blender 5.3.0 with its density reader, the preset library and the offline structures. After copying the file, enable execution in its properties. You can also launch it from the directory containing the AppImage.

```bash
./MOLVIZ-Studio-0.11.0-linux-x86_64.AppImage
```

The release targets x86_64 graphical Linux with glibc 2.35 or later. The host supplies a display, fonts and graphics drivers. WSL2 uses WSLg for the window. Bundled inputs support offline rendering. Fetching a new accession and using a remote model still require their respective services.

With FUSE available, the AppImage runtime mounts the bundled files. On a system without FUSE it automatically extracts the runtime into the user's temporary directory and reuses that copy on later launches. Allow about 2 GiB there on first launch. Settings, structures downloaded by Studio, and render history use the same user directories as the development build. [AppImage runtime configuration](https://github.com/VHSgunzo/uruntime/blob/v0.8.5/docs/CONFIGURATION.md)

Pass `--version` to check the release or `--cli` to use the embedded command-line tools. For example, this preview uses the included coordinates and Blender.

```bash
./MOLVIZ-Studio-0.11.0-linux-x86_64.AppImage --cli render --recipe hero_v1 --pdb 1ORC --preview --out ./portrait
```

## Run from a Linux development checkout

In the configured project directory, run the launcher from a graphical Linux session or a WSL terminal with WSLg.

```bash
./MOLVIZ-Studio.sh
```

On a clean Linux x64 installation, extract the distribution into a writable directory. Load Miniforge or put Conda on PATH, then run the launcher. It calls the Linux setup script on the first launch. The supplied locks install Python and the Tauri binding in .conda/molviz. Setup also installs the pinned Blender and density reader. Studio uses the system GTK 3 and WebKitGTK 4.1 runtime. On Ubuntu the launcher can extract missing webview libraries into .tools using the host’s APT package metadata. The release ships compiled web assets and local fonts. Node.js is used when rebuilding the interface from source. The launcher uses the installed environment directly on later launches.

```bash
module add Miniforge3/25.3.0-3  # On this workstation
bash MOLVIZ-Studio.sh
```

Both molviz-studio and molviz studio are available in the active project environment.

### Basic modeling presets

Use **All series** above the gallery to browse by the information you want the figure to show. Filtering changes the visible cards. Select a card to apply its recipe. Choose **Basic modeling** in the library selector. **Render preview** applies the selected recipe to the current structure.

| Group | Presets |
|---|---|
| Protein structure | Protein portrait, Chain assembly, Secondary structure, Sequence gradient, Ribbon topology |
| Ligands and sites | Ligand elements, Residue callout |
| Surfaces and density | Van der Waals surface, Density contour |

Basic presets use light backgrounds. Ligand elements displays a ligand in element colors. Residue callout labels the central Cα residue by its deposited identity. In a brief, a specific request such as “Label His 93” uses that residue if it can be identified in the selection.

### Project styles

In **Render studio**, change the library from **Basic modeling** to **Luminous Lab**. Choose a series or browse all six entries, then click a project. The selected project is the active recipe in **Inspector → Active preset**. Changing a library or series filter only changes which cards are visible. A project can also be selected directly from the recipe list or by its CLI ID. Each has a complete JSON file under `recipes/`.

| Series | Style | Input and effect |
|---|---|---|
| Design | Journal cover | A portrait with masthead space and depth of field. Focus falls on the selected ligand or a central protein residue. |
| Design | Active-site macro | A 130 mm portrait close-up with a view-aligned cut and distance-colored surface. The reference is one selected ligand or a central protein residue. |
| Blender for Chemists | Outlined plate | An element-colored molecular surface with an external ink contour and transparent background. |
| Blender for Chemists | Contact shadow | A molecular surface with a soft shadow in a transparent PNG. This style requires Cycles. |
| Blender for Biochemists | Section material | A capped, cool-colored protein section with a warm carbon highlight on the selected ligand when present. |
| Blender for Biochemists | Fold inside surface | A section through the protein surface reveals its intact cartoon. The cut follows the viewing direction and works without a ligand. |

**Preset camera** uses the automatic layout. **Interactive 3D view** uses the displayed composition. Macro intentionally crops the outer protein. Its colors encode distance in ångströms to the selected ligand centroid or the fallback Cα.

The default ligand selector (`represent.ligand` set to `*`) ranks non-water HETATM residues in the selected model and chain by heavy-atom count. It excludes single-heavy-atom residues and breaks ties by the lowest heavy-atom serial. To select a specific ligand, set `represent.ligand` to its deposited name in **Edit recipe JSON**. Set `represent.ligand_atom` to an atom serial to select one copy. With no matching ligand, the close-up uses the Cα nearest the protein's Cα centroid. The inspector’s **Selection details**, render console and `scene.json` identify the selection.

### Brady Johnston projects

Choose **Render studio → Brady Johnston** and select a series. Each card loads its own recipe. With **Interactive 3D view** active, switching cards for the same input preserves a manually adjusted camera. Preview and full-resolution export both use that view.

| Series | Recipe | What appears on your structure |
|---|---|---|
| Molecular Nodes | **Side-chain neighborhood** `bj_neighborhood_v1` | Side-chain heavy atoms on protein residues within 4.5 Å of the selected ligand. For a ligand-free protein the Cα nearest the protein centroid supplies the reference. Change `represent.detail_radius` to adjust the distance in Å. |
| Molecular Nodes | **Deposited conformers** `bj_ensemble_v1` | The selected protein model as a cartoon and up to four other deposited models as colored Cα traces in the same coordinate frame. A single-model input produces one cartoon. Change `represent.alternate_models` to limit the number of additional traces. |
| Blender for Biochemists | **Schematic lipid bilayer** `bj_bilayer_v1` | A schematic patch beneath the protein with two opposing leaflets and two tails per lipid. Its position is illustrative. The project manifest records this placement. |
| Blender for Biochemists | **DNA base rails** `bj_dna_v1` | Rails follow deposited C4′ sugar positions. Colored plates follow the ring atoms of A, C, G and T. Works with DNA alone or protein–DNA complexes. A protein-only input retains its cartoon. |

Open the bundled `assets/1D3Z.pdb` to try conformers or `assets/1LMB.pdb` to try the DNA complex. Studio automatically selects DNA base rails when opening a DNA-only structure. The render's `scene.json` records the selected residues, model counts, membrane layout or base counts under `checks.project`. The research record links each operation to a lesson and includes replay commands. [Tutorial reproductions](../research/brady_johnston/README.md)

### Compose a figure in 3D

1. In **Render studio**, choose **Import structure**, select a local PDB or mmCIF file or enter an accession, then choose **Load structure**. The **3D view** uses the model, chain and alternate location selected by the recipe. Import the same path again to reload a file edited on disk.
2. Drag with the left mouse button to orbit. Hold **Shift** and drag horizontally to roll. Drag with the right or middle button to pan, and scroll to zoom. Double-click a backbone or ligand atom to center the camera on it. **Fit structure** restores the selected recipe's starting view.
3. Choose a recipe from the gallery and a style if available. After you move the camera, choosing a different preset or style for the same structure selection preserves the orientation, focal length, pan and zoom. The frame reflects the selected output aspect ratio.
4. Leave **Inspector → Composition** set to **Interactive 3D view**, then choose **Render preview** or **Render figure**. Both use the displayed perspective. Switch back to **3D view** to continue adjusting. **Preset camera** uses the recipe's automatic composition.

The interactive guide shows the protein backbone, DNA sugar traces where present, and non-water ligands with deposited bonds. Blender applies the selected materials, representation, lighting and annotations during export. The guide renders the mesh in WebGL and uses shaded, depth-sorted triangles in a 2D canvas when WebGL is unavailable. Density maps continue to use the recipe camera.

The job's recipe.json records the interactive camera for reuse with the same input. The camera target uses ångströms in the compiler's centered molecular frame. The up vector preserves roll. A manually composed close-up can crop the molecule at the image boundary, and scene.json records this in checks.cropped_by_view. Preset-camera recipes retain their full-structure framing checks.

## Workflows

| Workspace | Inputs and controls | Outputs |
|---|---|---|
| Render studio | Select a visual preset or load a custom JSON recipe in the editor. Choose coordinates or a map by file or accession. Adjust engine, compute device and samples. The JSON editor exposes camera, material, selection, resolution and density fields. | Preview or full PNG, editable Blender scene, scene manifest and provenance |
| Brief planner | Enter an English or Chinese brief, an optional structure, up to three rounds and model roles. **Settings → Model services** accepts a separate provider, model, endpoint and API key for the planner and critic. It can import the existing role JSON format. | Round previews, audit events, selected recipe, final render and Blender scene |
| Method mining | Select a method note, registered source URL, template recipe and optional structure. The example note is preloaded. | Candidate recipe, visual preview, editable scene and a line-referenced method record |
| Evaluation | Choose recipe regression, first-pass review or bilingual retrieval. First-pass review also accepts assignment, primary rating and human rating files. | JSON report and the suite's retained evidence |
| Run history | Select a previous job in the current workspace. | Rendered images, reports, settings snapshots and console logs |

On WSL with an NVIDIA GPU, leave **Compute device** on **Automatic** to use CUDA with a CPU fallback. Choose **CUDA** to require the GPU. The **Console** prints the backend and device name before each Cycles render, and a completed job saves them in scene.json. **OptiX** requires a working OptiX runtime and reports an error if unavailable. WSL Cycles presets with bloom use CPU compositing for the final glow so background rendering can run without a Vulkan or OpenGL context. EEVEE uses Blender's graphics device selection.

Click the rendered image to open its viewer. Choose **1:1**, **Fit**, **Zoom in** or **Zoom out**, and drag to pan a magnified image. In **Run output**, select a .blend artifact to open it in Blender or a JSON artifact to inspect its contents. **Open folder** opens the job directory.

## Files and model settings

Open **Brief planner → Model services** and choose a provider for **Planner** or **Image critic**. In either role, click the arrow beside **Model ID** or **Endpoint** to pick a suggestion, or type directly into the field. With the cursor in a field, press **↓** to open its menu, **Enter** to select or **Esc** to dismiss it. Select **Save settings** to use the choices in future runs.

Choose the endpoint and enter the API key, then open **Model ID**. Studio requests the current model list from that endpoint using the role's credentials. OpenAI, DeepSeek and local compatible servers use `/models`. Anthropic and Gemini use their native model lists, including additional pages. Reopen the menu or choose **Refresh model list** to check again. Entries with provider-supplied creation dates appear newest first. Other entries retain server order. A saved ID stays selected until you choose another.

The critic menu omits entries explicitly marked as text-only. **Vision unreported** means the provider does not publish the input modalities for that ID. An endpoint with restricted or unsupported model listing still accepts a manually entered ID. The server must support the selected role's inference protocol. [OpenAI models](https://developers.openai.com/api/reference/resources/models/methods/list) · [Anthropic models](https://platform.claude.com/docs/en/api/models/list) · [Gemini models](https://ai.google.dev/api/models) · [DeepSeek models](https://api-docs.deepseek.com/api/list-models/)

Preferences sets the output workspace, initially Documents/MOLVIZ. Each job gets a unique directory containing job.json, console.log and output/. Render and mining jobs also snapshot the submitted recipe. Planning jobs snapshot the role configuration. **Cancel job** cancels the worker and its child processes. The job status and existing evidence stay available in Run history.

When the catalog supplies creation dates, **Follow newest dated model** rechecks the service at the start of each planning job. It selects the newest dated entry available for that role, using provider order to break ties. Each job keeps the resolved model ID for all rounds and records it in `run.json`. On endpoints that omit dates, select an ID or a rolling alias offered by the provider. An endpoint that stops providing dates reports an error for a saved follow policy.

Paste the provider's key into **API key** and select **Save settings**. Each role has its own key. Leave the field empty for a local service that runs without authentication. Reopening the dialog shows a saved-key placeholder. Paste a replacement or click **Remove**, then save. Switching providers or changing the endpoint clears the saved key for that role. Existing environment-based configurations still work.

Studio stores saved keys in the current user’s preferences as plain text. The preferences file uses mode `0600`. The agent receives them through its input pipe. Job snapshots, console logs and exported recipes omit the keys. The default planner uses local rules and leaves visual review pending. Linux persists preferences in `$XDG_CONFIG_HOME/MOLVIZ/workbench.json` (normally ~/.config/MOLVIZ/workbench.json). On first launch it reads the workspace, Blender path and model roles from an existing Studio.conf. The desktop launcher caches newly downloaded structure files in the platform's user cache.

## Verify or build

To build the AppImage, start with the configured Linux x86_64 development checkout on Ubuntu 22.04. The packager uses a C compiler, `ldd`, `dpkg-query` and `mksquashfs` from squashfs-tools. It downloads a checksum-pinned static AppImage runtime on the first build. It takes Blender and Python from the project installation and collects the webview libraries from the workstation. It writes the executable and the Python wheel into `dist/`.

```bash
.conda/molviz/bin/python packaging/build_appimage.py
```

The source ZIP includes the compiled frontend, React source, Python host, coordinate assets and development launcher. To rebuild the web interface, use Node.js 22 or later and the committed npm lockfile from the project root.

```bash
(cd studio && npm ci && npm run build)
.conda/molviz/bin/python packaging/build_bundle.py
```

The native test imports a coordinate file in the real webview, adjusts its camera, starts Blender, and checks previews, full-resolution output, history and cancellation. Run it in a graphical session or under Xvfb.

```bash
.conda/molviz/bin/python -m pytest -q
./dist/MOLVIZ-Studio-0.11.0-linux-x86_64.AppImage --verify-desktop out/tauri
```

The local webview uses the precompiled PyTauri binding. The Node build bundles the selected Radix components and fonts into the release. The Python renderer receives camera and recipe data over Tauri IPC. [PyTauri wheel](https://pytauri.github.io/pytauri/latest/usage/pytauri-wheel/) · [Radix Themes](https://www.radix-ui.com/themes/docs/overview/getting-started)
