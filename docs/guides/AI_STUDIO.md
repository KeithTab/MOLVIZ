# AI Studio

**MOLVIZ Studio 1.2.0 · Linux x86_64**

Start with a molecular structure, describe the figure and optionally add up to three reference images. The planner writes Blender Python that builds the visible scene. Blender runs on this computer. You can open the result as a normal `.blend`, inspect the program and continue from any completed version.

[Illustrated PDF · 1.1](AI_STUDIO.pdf) · [First design](#first-design) · [Reasoning effort](#choose-reasoning-effort) · [What leaves the computer](#what-leaves-the-computer) · [Review and refine](#review-and-refine) · [Local recovery](#retry-a-failed-design-locally) · [Reuse a script](#reuse-a-script) · [Command line](#command-line) · [Troubleshooting](#troubleshooting)

![AI Studio with the input structure, 3D camera guide, run limits and design brief](../images/ai-studio.png)

## Choose a workspace

| Use | How the scene is authored | What you need |
|---|---|---|
| **Local Studio** | Choose one of 19 presets or use [Style lab](COMPOSITION.md). The compiler builds a scene from a validated recipe. | A local file or bundled example. The default workflow is offline. |
| **AI Studio** | A model writes the Blender objects, meshes, materials, lighting, world and camera in Python. A locked camera overrides model framing. | A local or remote model endpoint for creation and revision. Existing versions can be rendered locally. |
| **Tools → Brief planner** | Search presets or request edits within the recipe schema. | Local rules or a configured planner and optional critic. |
| **Library** | Inspect and star projects, recover a specific version or reuse its script. | The workspace directory containing the original job folders. |

AI Studio has its own input guide and execution path. It does not read the selected preset, retrieve a template or compile a local recipe. The two studios share the source selection and can exchange a hand-composed camera. The ribbon or density mesh in **3D view** is a positioning guide. **Preview** shows the actual Blender geometry.

## First design

1. **Open the 1.2.0 executable.** Download [Studio or Lite](https://github.com/KeithTab/MOLVIZ/releases/tag/v1.2.0) and follow the [launch instructions](DESKTOP.md#standalone-linux-executable). The desktop opens on the bundled `1MBO` structure. Select **AI Studio**. On a narrow screen, click the panel icon on the left to see **Inputs**. Drag either divider to resize a panel, double-click it to reset its width or use the arrow keys while the divider has focus.
2. **Set the planner.** Click **Set up model** or the model name. In **Workspace settings → Model services**, choose a provider under **Planner**. Select an endpoint, enter the API key if required, then pick or type a model ID and save. A compatible local server can work without credentials. The **Local rules** option belongs to the recipe planner. AI Studio creation needs a model that can produce Python.
3. **Choose the input.** Use **Import structure** for a PDB, mmCIF, MRC or MAP file, or a supported accession. For assemblies, click a chain or **All chains**. For density, set **Isovalue** and **Stride**, then click **Update contour**. Keep the molecular input even if the reference already shows a molecule. MOLVIZ reads coordinates from the selected input file.
4. **Frame the molecule.** Drag to orbit, right-drag to pan and scroll to zoom. Double-click a point on a coordinate guide to center it. For overlapping arms, press **B** or click **Broadside view**. This looks along the shortest principal axis, fits the input into the current frame and leaves its coordinates untouched. Drag to refine the angle or press **0** to return to the starting view. Turn on **Lock 3D camera** to keep that pose. Leave it off to let the planner compose the camera. **Open in AI Studio** from Local Studio also transfers the active coordinate view and output size.
5. **Add visual direction.** Write a brief in English or Chinese. You can also use **Choose reference image** with a PNG, JPEG or WebP up to 24 MiB and 32 million pixels. A reference alone can be the brief. For a vision-capable model, enable **Send reference thumbnails** if you want it to see the images. By default the planner receives measured appearance data, including the dominant palette and up to two small, saturated accent colors. These colors come from the image and have no automatic chemical meaning.
6. **Set a limit.** For a first test, select **1280 × 720**, **8 samples**, **2 API calls** and keep **Send previews for review** off. An explicit model ID leaves one request for a possible script repair after the initial generation. Review requires a separate request. A service using model discovery can spend requests on the catalog.
7. **Start the run.** Click **Start design** or press **Ctrl + Enter** in the brief. Keep the application open. The right panel records the Python build, preview, any review or correction, and the full-resolution export. **Cancel job** stops local work. Requests already sent can still incur charges.
8. **Open the results.** Choose **Preview**. The winning version displays the final PNG when it is ready. Click **Final** to see its lower-resolution preview or click the image to inspect it at full size. **Blender** opens the scene. **Save** exports a copy of the PNG, Blender scene or Python program to a new filename.

Example brief for the included structure

> Show the protein as a sculpted ribbon with a smooth transition from cobalt to turquoise. Use warm amber only for hetero atoms already in the input. Keep a clean white background, a soft directional shadow and generous margins. Avoid labels and extra molecules.

The starter phrases in the conversation panel fill the brief. They do not load a preset or make a request.

## Choose reasoning effort

Open **Workspace settings → Model services**, choose **DeepSeek** and enter the model ID. Under **Reasoning effort**, choose a default for **Planner** and, if configured, a separate default for **Image critic**. Click **Save settings**. These defaults also apply to the shared model services in the recipe tools.

![Planner set to High and image critic set to Low in Workspace settings](../images/ai-effort.png)

| Control | API value | When to try it |
|---|---|---|
| **Off** | `none` | Keep the previous Flash behavior. Useful for short, well-specified edits. |
| **Low** | `low` | Try a focused adjustment to a material, light or background. |
| **High** | `high` | Start here for a new design with a reference and several constraints. |
| **Max** | `max` | Try a harder composition when there is room in the time and token budget. |

**For one design**, click **Planner effort** under the model name in AI Studio. If you enable **Send previews for review** and have a separate DeepSeek critic, **Review effort** appears below it. With no separate critic, the planner reviews using the same level. The quick selection resets after submission. The run history shows the submitted values even when the next run has a different default.

A higher level can increase latency and billed tokens. It gives the model more room to reason. It cannot guarantee correct Python or change Cycles samples, resolution or the number of API calls allowed. To test one generation, pin the model ID, disable review and set **API calls** to **1**. No request will remain for repairs.

Use `deepseek-flash` for a reference thumbnail or preview on the official service. The text-only `deepseek-v4-pro` can plan from measurements with both image switches off. A separate vision critic can review its previews. Existing official Flash profiles start at **Off**. Pro defaults to **High**. A custom endpoint can offer **Auto** to keep the service default. When the [model catalog](https://api-docs.deepseek.com/api/list-models/) supplies supported levels, Studio uses them in the selector. Other providers retain their own request formats.

Official [thinking mode](https://api-docs.deepseek.com/guides/thinking_mode/) uses [streaming Chat Completions](https://api-docs.deepseek.com/api/create-chat-completion/). Only the final answer is used. Reasoning text is discarded. **Waiting for the model** changes to **Receiving model response** when data starts arriving. Studio waits for a complete response before validating a script. A broken stream never triggers an automatic network retry. An active stream may use the remaining project time. Individual socket operations time out after at most four minutes. Allow time for the Blender export too.

## What leaves the computer

| Choice | Data sent to the configured service |
|---|---|
| Create or refine | The brief, output framing requirements, structure statistics and reference appearance measurements. Later edits may include earlier instructions, part of the generated program and scene labels. |
| Script repair | The rejected edit or an excerpt, short diagnostics and relevant lines. Repairs use the original edit context. |
| **Send reference thumbnails** | Reduced PNGs stripped of file metadata, in the chosen order. A review can receive these alongside the preview. |
| **Send previews for review** | The review service receives the rendered preview, brief and measurements. The planner receives actionable feedback for the next edit. |
| Render selected version, save files or reuse a script | No model requests. Importing an uncached accession can still contact a public structure archive. |

The host keeps the source coordinate file, local paths, full-resolution image files and API credentials out of the model prompt. A brief, visible watermark, scene label or earlier model-generated code can contain identifying information. Check your material before sharing it, especially when switching providers. A thumbnail retains visible text and image content. Both image permissions start off and reset after submission, when reopening a project, importing a structure or saving settings. Removing or adding a reference also resets reference sharing.

Choose a separate vision model under **Image critic** if appropriate. When **Send previews for review** is enabled and no separate critic is configured, AI Studio asks the planner to review. Select a vision-capable planner in that case. With a text-only service, leave both image controls off. [Model selection and local credential storage](DESKTOP.md#files-and-model-settings)

The **API calls** limit applies to a single run. It covers automatic catalog pages, generation, a possible protocol fallback, repairs and visual review. Opening a model list manually in settings is a separate action. The counter advances before each attempted service request, including requests that fail. The token count sums only the usage data the service reports. It can be incomplete. It is not a price quote.

## Review and refine

| Control | Meaning |
|---|---|
| **Rounds** | Up to five successful preview iterations when review is on. With review off, a run requests one design. |
| **API calls** | 1–12 requests per run. A budget of six can fit three generation and review pairs with fixed model IDs and no repairs. |
| **Minutes** | 1–90 minutes of project time. A time limit can interrupt export. Earlier verified versions remain available. |
| **Samples** | 1–512 Cycles samples for the final render. A preview uses at most six samples and a longest side of 768 pixels. |
| **Check geometry** | Require sampled visible geometry near the source. The hidden source integrity and scene checks always run. |
| **Device** | On WSL, **Automatic** tries CUDA and can fall back to CPU. **CUDA** requires a compatible device. **OptiX** requires a functioning OptiX runtime. |

**Preview** updates after each successful Blender attempt. A score is a visual judgment from 1 to 5. When the critic requests changes, another edit opens the preceding scene. The best scored version wins, with the earlier one winning a tie. A missing score is displayed as unrated. A review can fail while a valid scene is still exported. A syntax or build error can trigger a correction while calls and time remain. A repeated identical failed response stops the loop. Inspect rejected text in **Code** or the job log.

![Two Blender previews, a draggable comparison and a review timeline in a local test session](../images/ai-compare.png)

The illustrated example uses a local test service and real Cycles previews. Its ratings illustrate the interaction.

- Select **Compare**, choose a reference, another version or the parent preview and drag the divider. Both images retain their aspect ratios. The slider also accepts arrow keys.
- Select any version to inspect it. **Code** shows its cumulative `program.py`. The `edit.py` entry, when available, contains just that step. A rejected response is stored as plain text.
- Type a change such as “Keep the geometry and camera, soften the rim light and make the background warmer.” Click **Refine version**. This creates a separate job with a link to its parent. The model edits the selected scene or requests a clean rebuild.
- To change framing without a model, open **3D view**, position the saved input, enable **Lock 3D camera**, and use **Version actions (…) → Render selected version**. This renders the existing scene with the chosen output settings. Standard centered perspective cameras can be restored to the guide. Other camera projections use an approximate guide.
- The **Blender** button opens an archived scene with automatic script execution disabled. Use **Save** to make a working copy before editing externally. Changes to a stored version can invalidate its integrity checks.

## Retry a failed design locally

When a complete script reached the computer but the first scene could not be built, the text may still be usable after a software update. Recovery uses the archived structure and camera lock. The original failure remains available for comparison.

1. Open **Library**, select the failed AI Studio design and click **Open in AI Studio**.
2. Click **Inspect rejected code** or **Code**. Choose a `rejected-XX.txt` entry and read the script. A failed generation may have several proposed edits.
3. Set the output resolution, samples and device. Click **Retry locally**. Studio verifies that the selected text and archived coordinates have not changed and checks the script again before building a new scene. No model credentials, API requests or image transfers are needed.
4. If validation or construction still fails, inspect the new error. Recovery cannot supply missing Python or repair a program that still violates the current rules. For a project with a completed preview, use that version instead. A connection failure before a full answer leaves no text to retry.

**What can change during a retry?** Studio can remove a recognized closing tag left by the model, correct a Blender property or mesh binding, protect the hidden coordinate archive and replace some repeated sphere operators with direct mesh construction. The activity log records these adjustments. Compare the original rejection with the new version's `program.py` before using the scene. Earlier projects without a stored rejection hash can only verify the bytes you select now.

## Reuse a script

1. Click the star next to **Versions** to save the selected script. The star on a Library card marks the whole project.
2. Open **Library → Saved scripts** and choose a project. Open its saved version. Use **3D view** to see the stored source, even if the imported file has moved.
3. Import another input in AI Studio. Click **Reuse vXX on …** to run the previous script against the new coordinates. You can also import a target in Local Studio, open the saved version in Library, and use **Version actions (…) → Apply script to …**. This is local execution. Programs that depend on particular chains, atom names or grids may require a fresh design.
4. For a recipe workflow, use **Version actions (…) → Use colors and lighting in Local Studio**. This measures the rendered image and applies its appearance to the active local design. Geometry and arbitrary Blender shaders remain in the AI project.

## Command line

Run `molviz ai --help` in the project environment or use the AppImage's `--cli ai` entry point. These commands assume a local OpenAI-compatible service is already running. Replace `your-model-id` with the model served by that endpoint.

```json
{
  "planner": {
    "provider": "compatible",
    "endpoint": "http://127.0.0.1:11434/v1",
    "model": "your-model-id"
  }
}
```

Save that configuration as `models.json` in the directory containing the downloaded AppImage. Use the desktop settings for direct API key entry or the existing [CLI role configuration](CLI.md#local-agent-and-text-mining) for authenticated services. Each output path must be absent or empty.

```bash
studio=./MOLVIZ-Studio-1.2.0-linux-x86_64.AppImage
"$studio" --cli ai --pdb 1MBO --model-config models.json \
  --brief "A teal sculpted ribbon on warm white" \
  --resolution 1280 720 --samples 8 --calls 2 --out figures/original

"$studio" --cli ai --refine figures/original --version-id v01 \
  --brief "Preserve the shape and warm the lighting" \
  --model-config models.json --calls 2 --out figures/warmer

"$studio" --cli ai --export figures/original --version-id v01 \
  --resolution 2400 1600 --samples 48 --out figures/print

"$studio" --cli ai --reuse figures/original --version-id v01 \
  --pdb 1AKI --out figures/another-input

# Only for a first design that failed after receiving a script.
"$studio" --cli ai --recover figures/failed/rejected-01.txt --out figures/recovered
```

Repeat `--reference image.png` up to three times. Add `--send-references` to share reduced images and `--review` to share previews. Use `--rounds 2 --calls 5 --minutes 12` for a bounded run. Pass `--camera pose.json` to lock a pose with `direction`, `lens` and `view` as saved in `session.json` under `settings.camera`. For a desktop job, pass its `output/` directory to `--refine`, `--reuse` or `--export`.

For a DeepSeek planner, use a config such as `{"planner":{"provider":"deepseek","model":"deepseek-flash","reasoning_effort":"low"}}`. The CLI reads `DEEPSEEK_API_KEY` for the official host. Keep secrets out of the JSON file. Set `--effort high` to override the planner for one run. Use `--review --critic-effort low` when the file also contains a DeepSeek critic. Valid CLI and JSON values are `none`, `low`, `high` and `max`.

## Project files

| File in the output directory | Purpose |
|---|---|
| `session.json` | Role defaults resolved for this job, effort per generation or review, request and token counts, input identity, limits, events, version hashes, scores and selected result |
| `.coordinates.json` | Private local snapshot used to restore the original molecular frame |
| `reference-1.png` to `reference-3.png` | Reduced local copies for comparison |
| `v01/`, `v02/`, … | Editable Blender scenes, previews, model edits, cumulative Python, scene details and logs |
| `final/` | Final `render.png`, `scene.blend`, `program.py`, `scene.json`, `provenance.json` and render log |
| `rejected-XX.txt` | Diagnostic text from a rejected attempt, when present |

The Python file uses the Studio runtime. Use **Reuse** or `--reuse` to execute it. Opening the Blender project does not require the model or the Python file.

### Geometry and camera helpers

| Binding | Use |
|---|---|
| `atoms`, `ligands`, `waters` | The default atom selection excludes water. Ligands include non-water hetero atoms and may include ions. Inspect residue names before assigning labels. Water remains available explicitly. |
| `traces`, `bonds`, `bond_pairs` | Backbone segments, deposited serial pairs and the corresponding position pairs for drawing. No bonds are inferred by the helper. |
| `density` | The selected density contour for MRC and MAP inputs. |
| `add_surface(name, centers, material)` | A Gaussian envelope of the supplied atoms. This is an illustrative approximation. Use the density input for experimental contours. |
| `add_spheres(name, centers, radius, material)` | One smooth mesh for a group of atoms with a common material. An empty group returns `None`. |
| `add_bonds(name, pairs, radius, material)` | One cylinder mesh for a group of position pairs. |
| `frame_subject(margin=0.1)` | Fit a perspective camera along its current viewing axis. Call after setting rotation and lens. |
| `frame_broadside()` | Fit a planar or branched subject using its principal axes. The axes require at least three non-collinear points. Both camera helpers preserve a locked view. |

The script also receives `scene`, `world`, `camera` and `radius`. For example, a script can group all protein atoms into one surface, then use a second material for a ligand group. A user can request this in the brief without writing any code.

## Execution boundary and scientific limits

AI Studio validates Python syntax and permitted operations, then uses a separate Linux [Bubblewrap process](https://github.com/containers/bubblewrap/blob/main/README.md) for scene construction and another for rendering. For an explicit CUDA or OptiX request, Studio also checks for a compatible device before making a model request. The build process sees the selected inputs, read-only runtime resources and a private output area. It has no model keys or external network connection. The renderer reopens the scene with automatic script execution disabled and uses the selected Cycles device. AI Studio refuses to execute generated programs if the isolated worker cannot start. The AppImages include the helper. Source installations need Bubblewrap and a host policy permitting its use.

The archived input mesh, script hashes and proximity checks help detect mistakes. They cannot establish scientific accuracy. A decorative sphere, a color region or an inferred surface may be an artistic choice. Check atom identity, bonds, contacts, scale, selection, labels and any claimed molecular feature against the source before scientific use. Use Local Studio when you require the recipe compiler's representation-specific checks. Treat generated programs and Blender files as untrusted content. [Blender guidance on Python security](https://docs.blender.org/manual/en/latest/advanced/scripting/security.html)

## Troubleshooting

| Symptom | Action |
|---|---|
| **Set up model** remains visible | Choose a planner with an actual model ID in Workspace settings and save. |
| HTTP 400 on image input | Check whether the chosen model and endpoint accept images. Try a text-only run with the two image switches off. |
| Connection failed or answer incomplete | Check the network, service and request history. Check account usage before submitting again. An absent token count means no usage information arrived. |
| The selected effort is unavailable | Check the model ID and refresh the model menu. A proxy may expose a subset of the official levels. |
| Scene construction reached its CPU limit | Use grouped spheres, bonds or an envelope. Avoid a separate Blender operator for every atom. If the script came from an older build, try [local recovery](#retry-a-failed-design-locally). |
| The rating is missing | Inspect the review event, call limit and critic's vision support. A completed preview is still usable. |
| The model returns invalid Python | Inspect **Code → rejected-XX.txt** and the error line. Ask for one small edit to the last valid version. |
| The isolated worker fails to start | Check Blender 5.3, the Bubblewrap executable and the host's user namespace policy. Local Studio remains available. |
| A script fails with another input | Inspect the structure selection. Use a compatible input or ask for a new program with a more general representation. |
| The original scene changed on disk | Choose an intact archived version. Save external edits in a separate file. |
| No space for another version | Use **Open project folder** and archive whole project folders, including hidden files. Each preview and final scene consumes disk space. |
