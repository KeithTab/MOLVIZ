# MOLVIZ Studio

MOLVIZ Studio on Linux uses Tauri 2 through PyTauri, React, Radix Themes and Three.js. It opens on the editable viewpoint of the bundled myoglobin structure. Switch between **Local Studio**, **AI Studio** and **Library** from the top bar. **Tools** contains Batch studies, Brief planner, Method mining and Evaluation. The gear opens Workspace settings. The lower bar reports the detected Blender version and NVIDIA memory use when available. Its theme button switches between light and dark modes.

Drag the side dividers to fit your display. Double-click one to restore its width, use arrow keys when it has focus or click the collapse buttons to give the center panel more space. Narrow screens open with fewer panels. The last split widths are saved locally.

![MOLVIZ Studio render workspace](../images/studio.png)

## Standalone Linux executable

Download one AppImage and [`SHA256SUMS`](https://github.com/KeithTab/MOLVIZ/releases/download/v1.3.1/SHA256SUMS) from [MOLVIZ Studio 1.3.1](https://github.com/KeithTab/MOLVIZ/releases/tag/v1.3.1). Choose [Studio](https://github.com/KeithTab/MOLVIZ/releases/download/v1.3.1/MOLVIZ-Studio-1.3.1-linux-x86_64.AppImage) for a single file with Blender 5.3.0 or [Studio Lite](https://github.com/KeithTab/MOLVIZ/releases/download/v1.3.1/MOLVIZ-Studio-Lite-1.3.1-linux-x86_64.AppImage) for an [existing Blender 5.3 installation](#studio-lite).

Both editions include CPython 3.12, Pillow, NumPy, Tauri, GTK 3, WebKitGTK 4.1, the density reader, MCP server, presets and offline structures. In the file properties, enable execution and double-click the file from a Linux desktop or WSLg. To launch Studio from a terminal, run these commands in the download directory. For Lite, substitute the Lite filename on the first line.

```bash
studio=./MOLVIZ-Studio-1.3.1-linux-x86_64.AppImage
sha256sum --check --ignore-missing SHA256SUMS
chmod +x "$studio"
"$studio"
```

When upgrading, keep the executable in a persistent folder. If an MCP client points directly at an older filename, [register the new path](MCP.md#connect-once) and restart the client.

The release targets x86_64 graphical Linux with glibc 2.35 or later. The host supplies a display, fonts and graphics drivers. WSL2 uses WSLg for the window. Bundled inputs support offline rendering. Fetching a new accession and using a remote model still require their respective services.

With FUSE available, the AppImage runtime mounts the bundled files. On a system without FUSE it automatically extracts the runtime into the user's temporary directory and reuses that copy on later launches. Allow 1.5 GiB there for the standalone build or 512 MiB for Lite. Settings, structures downloaded by Studio, and render history use the same user directories as the development build. [AppImage runtime configuration](https://github.com/VHSgunzo/uruntime/blob/v0.8.5/docs/CONFIGURATION.md)

Pass `--version` to check the release, `--runtime-info` to inspect the edition and default Blender path, or `--cli` to use the embedded command-line tools. For example, this preview uses the included coordinates and Blender.

```bash
./MOLVIZ-Studio-1.3.1-linux-x86_64.AppImage --cli render --recipe hero_v1 --pdb 1ORC --preview --out ./portrait
```

### Studio Lite

Use `./MOLVIZ-Studio-Lite-1.3.1-linux-x86_64.AppImage` to reuse a local Blender 5.3 installation for rendering, evaluation and opening saved scenes. Lite shares Studio's interface, CLI, structure examples, presets, reference analysis, C++ geometry and MRC reader. It runs without a separate Conda environment and never downloads Blender in the background.

Open **Workspace settings → Blender executable** and choose the executable file. The desktop saves this preference for future jobs. A blank field uses the default. The CLI reads the default directly.

1. An explicit `MOLVIZ_BLENDER` path takes priority.
2. Studio uses its bundled Blender if present. The source checkout uses its pinned installation under `.tools/`.
3. Lite looks in `$XDG_DATA_HOME/MOLVIZ/blender-5.3/blender` (normally `~/.local/share/MOLVIZ/blender-5.3/blender`), then `/opt/blender-5.3.0-linux-x64/blender`.
4. The final candidates are `blender-5.3` and `blender` on `PATH`.

To reuse the Blender installation from a configured checkout, run the following once from its root. The link belongs to MOLVIZ and leaves the system default unchanged. If you move the checkout, select the new Blender path in Workspace settings.

```bash
data_home="${XDG_DATA_HOME:-$HOME/.local/share}/MOLVIZ"
mkdir -p "$data_home"
ln -sT "$PWD/.tools/blender-5.3.0-linux-x64" "$data_home/blender-5.3"
./MOLVIZ-Studio-Lite-1.3.1-linux-x86_64.AppImage --runtime-info
```

Use the standalone AppImage to transfer Studio to a computer without Blender. It includes all Cycles CPU, CUDA and OptiX paths exposed by Studio, and supports EEVEE. It omits AMD HIP device kernels, the HIP denoiser and several external development and interchange bindings. Use a full Blender installation for independent add-on or USD Python development. [Package contents and measurements](../development/PERFORMANCE.md)

## Run from a Linux development checkout

In the configured project directory, run the launcher from a graphical Linux session or a WSL terminal with WSLg.

```bash
./MOLVIZ-Studio.sh
```

On a clean Linux x64 installation, extract the distribution into a writable directory. Load Miniforge or put Conda on PATH, then run the launcher. It calls the Linux setup script on the first launch. The supplied locks install Python and the Tauri binding in .conda/molviz. Setup also installs the pinned Blender and density reader. Studio uses the system GTK 3 and WebKitGTK 4.1 runtime. On Ubuntu the launcher can extract missing webview libraries into .tools using the host’s APT package metadata. The checkout ships compiled web assets and local fonts. The launcher and Linux packager read these assets directly. The launcher uses the installed environment directly on later launches.

```bash
module add Miniforge3/25.3.0-3  # On this workstation
bash MOLVIZ-Studio.sh
```

Both `molviz-studio` and `molviz studio` are available in the active project environment. AI Studio also requires the unprivileged Linux `bubblewrap` package and a host policy that permits user namespaces. The AppImages carry a copy of the helper. An unavailable worker stops generated scene execution before model generation. Local Studio has no dependency on this worker.

## Find a preset

The strip below the structure shows one collection at a time. Use its arrows to move through the cards. **Browse all** opens a searchable grid of all 19 presets. Search by name, recipe ID, series or collection. Selecting a result closes the browser and brings that card into view. The nine basic thumbnails use the existing regression images. Icons identify the ten author studies.

### Basic modeling presets

Use **All series** above the gallery to browse by the information you want the figure to show. Filtering changes the visible cards. Select a card to apply its recipe. Choose **Basic modeling** in the library selector. **Render preview** applies the selected recipe to the current structure.

| Group | Presets |
|---|---|
| Protein structure | Protein portrait, Chain assembly, Secondary structure, Sequence gradient, Ribbon topology |
| Ligands and sites | Ligand elements, Residue callout |
| Surfaces and density | Van der Waals surface, Density contour |

Basic presets use light backgrounds. Ligand elements displays a ligand in element colors. Residue callout labels the central Cα residue by its deposited identity. In a brief, a specific request such as “Label His 93” uses that residue if it can be identified in the selection.

### Project styles

In **Local Studio**, change the library from **Basic modeling** to **Luminous Lab**. Choose a series or browse all six entries, then click a project. The selected project is the active recipe in **Inspector → Active preset**. Changing a library or series filter only changes which cards are visible. A project can also be selected directly from the recipe list or by its CLI ID. Each has a complete JSON file under `src/molviz/resources/presets/luminous_lab/`.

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

Choose **Local Studio → Brady Johnston** and select a series. Each card loads its own recipe. With **Interactive 3D view** active, switching cards for the same input preserves a manually adjusted camera. Preview and full-resolution export both use that view.

| Series | Recipe | What appears on your structure |
|---|---|---|
| Molecular Nodes | **Side-chain neighborhood** `bj_neighborhood_v1` | Side-chain heavy atoms on protein residues within 4.5 Å of the selected ligand. For a ligand-free protein the Cα nearest the protein centroid supplies the reference. Change `represent.detail_radius` to adjust the distance in Å. |
| Molecular Nodes | **Deposited conformers** `bj_ensemble_v1` | The selected protein model as a cartoon and up to four other deposited models as colored Cα traces in the same coordinate frame. A single-model input produces one cartoon. Change `represent.alternate_models` to limit the number of additional traces. |
| Blender for Biochemists | **Schematic lipid bilayer** `bj_bilayer_v1` | A schematic patch beneath the protein with two opposing leaflets and two tails per lipid. Its position is illustrative. The project manifest records this placement. |
| Blender for Biochemists | **DNA base rails** `bj_dna_v1` | Rails follow deposited C4′ sugar positions. Colored plates follow the ring atoms of A, C, G and T. Works with DNA alone or protein–DNA complexes. A protein-only input retains its cartoon. |

Open the bundled `src/molviz/resources/structures/1D3Z.pdb` to try conformers or `src/molviz/resources/structures/1LMB.pdb` to try the DNA complex. Studio automatically selects DNA base rails when opening a DNA-only structure. The render's `scene.json` records the selected residues, model counts, membrane layout or base counts under `checks.project`. The research record links each operation to a lesson and includes replay commands. [Tutorial reproductions](../../research/brady_johnston/README.md)

## Compose a figure in 3D

1. In **Local Studio**, choose **Import structure**, select a local PDB or mmCIF file or enter an accession, then choose **Load structure**. The **3D view** uses the model, chain and alternate location selected by the recipe. Import the same path again to reload a file edited on disk.
2. Drag to orbit and scroll to zoom. The floating toolbar lets you switch between orbit and pan, zoom in or out and restore the selected recipe's starting view.
3. Choose a recipe in the preset strip or **Browse all**. Use **Inspector → Render settings → Output** to select an image size. After you move the camera, choosing a different preset or style for the same structure selection preserves the orientation, focal length, pan and zoom. The frame reflects the selected output aspect ratio.
4. Leave **Inspector → Camera** set to **Interactive 3D view**, then choose **Render preview** or **Render figure**. Both use the displayed perspective. Switch back to **3D view** to continue adjusting. **Preset camera** uses the recipe's automatic composition.

The **Focus mode** button beside **Figure** hides both side panels and the preset strip. Corner marks indicate the camera frame. Exit with **Esc** or the same button. Focus mode and window resizing preserve the composed camera. In the default workspace, the white frame also distinguishes portrait and square crops. The zoom readout is relative to the initial camera.

| Action | Mouse | Keyboard |
|---|---|---|
| Orbit | Left drag in Orbit mode | **O** selects Orbit |
| Pan | Right or middle drag | **P** selects Pan for left drag |
| Roll | Shift and horizontal drag | |
| Zoom | Scroll or use the toolbar | **+** and **−** |
| Restore the starting view | Fit structure | **0** |
| Center on a backbone or ligand anchor | Double-click | |

The **?** button in the floating toolbar lists the controls. The `</>` button in the inspector opens the recipe JSON editor. The size menu includes landscape, square and portrait formats within the recipe bounds. A custom size set in JSON appears as the current value.

The interactive guide shows the protein backbone, DNA sugar traces where present, and non-water ligands with deposited bonds. The blue and violet ribbon uses a smoother mesh for small structures. WebGL adds shadows to small opaque guides. Without WebGL, a 2D canvas displays shaded, depth-sorted triangles. Blender applies the selected materials, representation, lighting and annotations during export. Density maps use the recipe camera.

On WSL, Studio defaults to CPU painting for the WebKit interface to prevent a Mesa error when closing the window. This preserves WebGL for the 3D guide and the selected Blender compute device for rendering. The host respects an explicit `WEBKIT_SKIA_ENABLE_CPU_RENDERING` setting.

The job's recipe.json records the interactive camera for reuse with the same input. The camera target uses ångströms in the compiler's centered molecular frame. The up vector preserves roll. A manually composed close-up can crop the molecule at the image boundary, and scene.json records this in checks.cropped_by_view. Preset-camera recipes retain their full-structure framing checks.

## Style lab

Choose **Local Studio → Style lab** to work on a v2 design. **Current scene** starts from the active recipe. **New composition** generates a new design from the selected input. Enter a brief, choose a reference image, or edit the design directly. Click **Generate draft** after changing the reference or brief. Inspect the 3D guide and edit the material graph, molecular layers and lights. Choose **Apply to scene** and render a preview. Select **Figure → Compare style** to compare the result to the reference.

In **Brief planner**, choose **Free composition** for a local reference-matching loop. This mode optionally uses configured model roles. Sending the reference thumbnail to the planner requires its own checkbox. A configured image critic receives rendered previews when model use is enabled.

In **Run output**, select a v2 `recipe.json`. **Use recipe in studio** checks the original file digest and restores that input and recipe. **Apply style to current input** reuses the design on the current structure. Click `design.py` to inspect the generated Blender program. Open `scene.blend` for manual editing and replay. [Step-by-step guide](COMPOSITION.md)

## AI Studio

Click **AI Studio** or **Open in AI Studio** in the Local Studio project panel. The latter brings across the coordinate view and output size. Choose the author for this job in the right panel.

- **Quick** creates a local study from the coordinates and up to three image samples. No service or API key is required. Use **Scene · All channels** under the reference to crop, narrow the channels or assign a chain. Keep **Review before export** on and click **Create local preview**.
- **Model** uses a planner configured under **Workspace settings → Model services**. Describe the figure in the brief. Reference thumbnails, preview critique and an optional native detail crop have separate controls.
- **MCP** gives a prepared project ID to an external client. Choose **Prepare project** and then **Start Codex** if the CLI is available, or **Copy instructions** for a connected client. [MCP walkthrough](MCP.md).

Use **Camera suggestions** for a full view or an appropriate close-up. Moving the guide enables **Lock 3D camera**. A reference cannot replace a locked camera. In **Preview** you can inspect a **Detail**, review the **Preview report** or select **Edit color** and click the surface or background. Choose a version and click **Export** to render it at output resolution. [AI Studio walkthrough](AI_STUDIO.md).

For several local structures, choose **Tools → Batch studies**. Add files, a shared reference if desired, and an output size. Start with previews and open each completed card for local edits. [Batch instructions](AI_STUDIO.md#batch-studies).

## Workflows

| Workspace | Inputs and controls | Outputs |
|---|---|---|
| Local Studio | Select a visual preset or load a custom JSON recipe in the editor. Choose coordinates or a map by file or accession. Adjust engine, device, samples and output size. The JSON editor exposes camera, material, selection, resolution and density fields. | Preview or full PNG, editable Blender scene, scene manifest and provenance |
| AI Studio | Import coordinates or a contour, add reference samples, choose a view and use Quick, Model or MCP. | Versioned Python, PNGs, Blender projects and a session record |
| Tools → Batch studies | Select 1–64 local structures with a shared appearance and per-input framing. | Independent editable AI Studio projects |
| Tools → Brief planner | Enter an English or Chinese brief, an optional structure, up to three rounds and model roles. **Settings → Model services** accepts a separate provider, model, endpoint and API key for the planner and critic. It can import the existing role JSON format. | Round previews, audit events, selected recipe, final render and Blender scene |
| Tools → Method mining | Select a method note, registered source URL, template recipe and optional structure. The example note is preloaded. | Candidate recipe, visual preview, editable scene and a line-referenced method record |
| Tools → Evaluation | Choose recipe regression, composition regression, first-pass review or bilingual retrieval. First-pass review also accepts assignment, primary rating and human rating files. | JSON report and the suite's retained evidence |
| Library | Search previous jobs, filter by workflow or open favorite projects and saved scripts. | Rendered images, versions, reports, settings snapshots and console logs |

On WSL with an NVIDIA GPU, leave **Device** on **Automatic** to use CUDA with a CPU fallback. Choose **CUDA** to require the GPU. Local Studio prints the backend and device name in the console. AI Studio records them in the render log. Both save them in `scene.json`. **OptiX** requires a working OptiX runtime and reports an error if unavailable. WSL Cycles presets with bloom use CPU compositing for the final glow so background rendering can run without a Vulkan or OpenGL context.

On WSLg, the Blender editor and EEVEE need a graphics context even when CUDA works. Studio checks for OpenGL 4.3 in a separate process. If the default driver fails this check and the software driver passes, Studio launches that Blender process with Mesa software OpenGL over X11. Opening a scene or rendering with EEVEE may then be slower. The 3D guide and background Cycles renders keep their own device settings. [Graphics options](CLI.md#renderer-and-hardware)

**Brief planner** and **Method mining** can reuse the active file. Click **Use** followed by its filename above the structure input. The **Library** search field filters jobs by name, workflow or status.

The **Figure** tab shows the output filename and pixel dimensions. Click the rendered image to open its viewer. Choose **1:1**, **Fit**, **Zoom in** or **Zoom out**, and drag to pan a magnified image. Open **Run output** beside **3D view** or select the job in **Library**. Select a .blend artifact to open it in Blender or a JSON artifact to inspect its contents. **Open folder** opens the job directory.

## Files and model settings

Open **Workspace settings → Model services** and choose a provider for **Planner** or **Image critic**. In either role, click the arrow beside **Model ID** or **Endpoint** to pick a suggestion, or type directly into the field. With the cursor in a field, press **↓** to open its menu, **Enter** to select or **Esc** to dismiss it. Select **Save settings** to use the choices in future runs.

The model configuration is shared by internal workflows. **AI Studio → Model** requests Blender Python and can ask the image critic for a structured review. When review is enabled without a separate critic, the planner handles the review. The default **Local rules** planner works only in the recipe workflows.

The following example uses **Tools → Brief planner** for a recipe-based design. For generated code, follow [AI Studio](AI_STUDIO.md#first-design).

1. Select **DeepSeek**, the endpoint `https://api.deepseek.com` and `deepseek-flash` for the planner. For visual scoring, select an image-capable model for **Image critic** as well. Enter the key for each active role.
2. Choose **Free composition**, select a structure and add a reference. The brief can stay empty. Enable **Use configured models**. To share the actual image with the planner, also enable **Send a reference thumbnail**.
3. Run one preview round to check connectivity or allow up to three for feedback. Open **Run output** for the final scene and the console log. A failed call shows the worker's diagnostic above the log.

For structured requests, Studio supplies the [JSON instructions](https://api-docs.deepseek.com/guides/json_mode/) automatically. For generated scenes, AI Studio asks for Blender Python as text. [Automatic adjustments and request limits](COMPOSITION.md#automatic-adjustments)

### DeepSeek reasoning effort

1. Open the gear menu and select **Model services**. Choose **DeepSeek** as the provider for the role you want to change. Set **Reasoning effort** to **Off**, **Low**, **High** or **Max**, then click **Save settings**. Other providers keep their existing controls.
2. Use the planner for script generation. A separately configured image critic can have its own default. Official Flash profiles without a saved value keep **Off**. The official V4 Pro default is **High**. Custom endpoints may offer **Auto** and a shorter list of choices. [DeepSeek thinking mode](https://api-docs.deepseek.com/guides/thinking_mode/)
3. In **AI Studio**, use **Planner effort** under the model name to change the next submission. **Review effort** appears for a separately configured DeepSeek critic when preview sharing is enabled. Without a separate critic, the planner handles review at its own level.
4. Check the submitted level and reported token total in the run history. A higher level can increase token use and latency. **API calls** limits requests. **Minutes** limits the entire job, including the final render. [Practical examples](AI_STUDIO.md#choose-reasoning-effort)

If a model call fails, check the message above the console in **Run output**. Studio does not retry a rejected DeepSeek request.

| Message | What to check |
| --- | --- |
| HTTP 400 or 422 mentioning JSON | Check the executable version with `--version`. A custom endpoint must preserve the system message and support JSON object output. |
| HTTP 400 or 422 mentioning an image | Use a vision model for the role that receives images. For text-only planning, clear **Send a reference thumbnail** and select **Manual review** for the critic. The planner still receives the measured appearance. |
| HTTP 400 or 422 mentioning context | Shorten the brief or reduce the number of layers and materials. |
| HTTP 401 | Verify the API key for the selected role and endpoint under **Model services**. |
| Thinking settings rejected | Confirm the provider and model ID, refresh its catalog and select a supported level. |
| TLS or incomplete response | Check the network and endpoint. No partial program is executed. Verify provider usage before starting another run. |

Choose the endpoint and enter the API key, then open **Model ID**. Studio requests the current model list from that endpoint using the role's credentials. OpenAI, DeepSeek and local compatible servers use `/models`. Anthropic and Gemini use their native model lists, including additional pages. Reopen the menu or choose **Refresh model list** to check again. Entries with provider-supplied creation dates appear newest first. Other entries retain server order. A saved ID stays selected until you choose another.

The critic menu omits entries explicitly marked as text-only. **Vision unreported** means the provider does not publish the input modalities for that ID. An endpoint with restricted or unsupported model listing still accepts a manually entered ID. The server must support the selected role's inference protocol. [OpenAI models](https://developers.openai.com/api/reference/resources/models/methods/list) · [Anthropic models](https://platform.claude.com/docs/en/api/models/list) · [Gemini models](https://ai.google.dev/api/models) · [DeepSeek models](https://api-docs.deepseek.com/api/list-models/)

The output directory in **Workspace settings** defaults to `~/Documents/MOLVIZ`. Each job gets a unique directory containing job.json, console.log and output/. Render and mining jobs also snapshot the submitted recipe. Planning jobs snapshot the role configuration. **Cancel job** cancels the worker and its child processes. The job status and existing evidence stay available in Library.

When the catalog supplies creation dates, **Follow newest dated model** rechecks the service at the start of each planning job. It selects the newest dated entry available for that role, using provider order to break ties. Each job keeps the resolved model ID for all rounds and records it in `run.json` for Brief planner or `session.json` for AI Studio. On endpoints that omit dates, select an ID or a rolling alias offered by the provider. An endpoint that stops providing dates reports an error for a saved follow policy.

Paste the provider's key into **API key** and select **Save settings**. Each role has its own key. Leave the field empty for a local service that runs without authentication. Reopening the dialog shows a saved-key placeholder. Paste a replacement or click **Remove**, then save. Switching providers or changing the endpoint clears the saved key for that role. Existing environment-based configurations still work.

Studio stores saved keys in the current user’s preferences as plain text. The preferences file uses mode `0600`. The agent receives them through its input pipe. Job snapshots, console logs and exported recipes omit the keys. The default recipe planner uses local rules and leaves visual review pending. Linux persists preferences in `$XDG_CONFIG_HOME/MOLVIZ/workbench.json` (normally ~/.config/MOLVIZ/workbench.json). On first launch it reads the workspace, Blender path and model roles from an existing Studio.conf. The desktop launcher caches newly downloaded structure files in the platform's user cache.

## Verify or build

Start with a configured x86_64 checkout on Ubuntu 22.04 and keep Miniforge on `PATH` so the build can collect installed package notices. AppImage builds require the unprivileged `/usr/bin/bwrap` from the `bubblewrap` package, a C compiler, a C++17 compiler, `strip`, `ldd`, `dpkg-query` and `mksquashfs` with Zstandard and XZ support. The first build fetches a checksum-pinned static AppImage runtime.

```bash
.conda/molviz/bin/python packaging/build_appimage.py --variant both
```

The default variant is `standalone`. Use `--variant lite` for just the smaller image. Both builds also write a portable Python wheel in the same version directory. A relative link at `dist/current` selects the active build. Its `SHA256SUMS` covers the versioned artifacts. Verify them with `(cd dist/current && sha256sum --check SHA256SUMS)`. The wheel uses the Python geometry implementation. The AppImages include a separately compiled native extension. A packager without a Blender checkout can supply the pinned reader and its distribution metadata through `MOLVIZ_MRC_SITE` when building Lite.

The public checkout includes the compiled React interface in `src/molviz/desktop/web/`, Python code, C++17 sources, bundled structures, documentation and Linux build tools. The React development tree and developer tests are separate. GitHub generates the source archives from the tagged commit. Use this command for a local source archive.

```bash
.conda/molviz/bin/python packaging/build_bundle.py
```

Local builds use the short launchers under `dist/current/`. To transfer an executable to another machine, copy the versioned AppImage from `dist/archive/v1.3.1/`. The short names are relative links.

The native test uses an isolated workspace. Pass `--layout-only` to the source test for window and interaction checks without Blender. Use `--study-only` to exercise the local reference, detail, edit, approval and batch workflow. The full check tests AI Studio chain selection, camera locking when adding a reference, a density guide and permission resets using simulated catalog entries. It imports a coordinate file in the real webview, adjusts its camera, creates a custom profile, rewires a material, runs both planning modes and checks previews, full-resolution output, history and cancellation. Run it in a graphical session or under Xvfb.

```bash
.conda/molviz/bin/python -m molviz.evaluation.tauri_smoke --layout-only --out /tmp/molviz-layout
./dist/current/MOLVIZ-Studio.AppImage --verify-desktop out/tauri
```

The local webview uses the precompiled PyTauri binding. The Node build bundles the selected Radix components and fonts into the release. Tauri IPC passes validated source and camera settings to the Python host, which starts the selected workflow. [PyTauri wheel](https://pytauri.github.io/pytauri/latest/usage/pytauri-wheel/) · [Radix Themes](https://www.radix-ui.com/themes/docs/overview/getting-started)
