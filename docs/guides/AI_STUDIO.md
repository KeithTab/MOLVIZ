# AI Studio

[**MOLVIZ Studio 1.3.1 · Linux x86_64**](https://github.com/KeithTab/MOLVIZ/releases/tag/v1.3.1)

Load a structure and use a reference image to guide its appearance. Review the result locally, refine the parts that matter, then export a PNG and an editable Blender project. A reference supplies visual cues. The structure or density map supplies the geometry.

[Illustrated PDF](AI_STUDIO.pdf) · [Quick study](#quick-study) · [Framing](#framing-with-a-reference-image) · [Model workflow](#first-design) · [Codex](MCP.md) · [Review](#review-and-refine) · [Troubleshooting](#troubleshooting)

![A completed local study of the 1LMB assembly using a reference palette and automatic framing](../images/ai-quick.png)

## Choose a workspace

| Choose | Best fit | What creates the scene |
|---|---|---|
| **AI Studio → Quick** | One reference, an immediate local preview | Studio measures selected cues and writes editable Blender Python locally. No model account. |
| **AI Studio → Model** | Text instructions, custom modeling and optional image critique | The configured planner writes Python and can revise the resulting Blender scene. |
| **AI Studio → MCP** | A project for Codex or another connected client | An external agent writes the program and requests local previews through [13 tools](MCP.md#tool-sequence). |
| **Tools → Batch studies** | The same appearance on several local structures | The Quick workflow fits and saves an independent scene per input. |
| **Local Studio** | A reproducible preset or explicit layer controls | A compiler uses one of 19 recipes or a [Style lab composition](COMPOSITION.md). |

The three AI Studio modes share source snapshots, a Blender worker, camera controls and checks. The selected Local Studio preset has no effect on them. All three need Blender 5.3 and working Linux process isolation. [Check your installation](DESKTOP.md#standalone-linux-executable).

## Quick study

1. [Launch the downloaded AppImage](DESKTOP.md#standalone-linux-executable). Choose **AI Studio → Quick**. To try the workflow, keep the included myoglobin. For your own data, use **Import structure** and choose PDB, mmCIF, MRC or MAP.
2. Choose the output size first. For a short test use **1280 × 720** and **8 samples**. Pick **Automatic** for compute fallback or **CPU** for a CPU-only run.
3. Click **Choose reference image**. Choose a single still PNG, JPEG or WebP up to 24 MiB and 32 megapixels. For a checkout example, use `src/molviz/evaluation/golden/figure_chains_v1.png`. An image is optional.
4. Leave **Representation** on **Automatic**, or choose **Ribbons & bases**, **Surface** or **Atoms**. Automatic uses a rough estimate of how solid the subject looks. A flat color swatch alone supplies no shape cue. A map always uses the imported contour.
5. Compose the [camera](#framing-with-a-reference-image) if needed. Keep **Review before export** on and click **Create local preview**. The result is the first editable version, `v01`. The right panel shows the steps and zero model calls.
6. Use **Preview report**, **Detail** or **Edit color** to inspect and adjust the result. Select **Export v01** when it is ready. Use **Save** for copies of `render.png`, `scene.blend` or `program.py`. The folder icon opens the project.

Try **Illustrated edges** for flatter color and dark contours. The line width varies with shape and angle. These lines have no chemical meaning. Quick measures appearance. For instructions such as “add labels on the left” or “make one chain translucent”, choose **Model** or **MCP**.

## Sample an image

Open the small **Scene · All channels** control beneath a reference. Drag a rectangle over the area you want to use. **Apply reference** replaces that selection. **Add as sample** retains the original and adds another selection from the same file. You can use up to three samples in total, including separate files.

![Selecting a region and choosing which visual channels it controls](../images/ai-reference.png)

| Channel | What to select | What can change |
|---|---|---|
| Colors | A clean area with the desired pigments | Main palette and smaller accent colors |
| Finish | A representative lit surface | Roughness and fine surface texture |
| Shape style | A region containing the characteristic silhouette | Ribbon or surface, with relief on detailed envelopes |
| Lighting | A representative lit and shaded area | Side balance, contrast and highlight strength |
| Background | A clear area around the subject | Use **Background** alone for a flat or graded patch |
| Depth | A scene with depth separation | A restrained focus effect |
| Framing | The full subject with the intended margins | Estimated proportions and occupied space when the camera is unlocked |

**Example with two chains.** Open 1LZH, leave **All chains** selected and load an image with blue and gold regions. Sample the blue area. Under **Apply to**, choose chain A and keep only **Colors**. Click **Apply reference**. Reopen that sample, select the gold region, choose chain B and click **Add as sample**. Select **Surface** and preview. The chains come from the current structure. Check the actual chain IDs before assigning targets.

Use **Colors** for pigment or **Background** alone for paper. Studio lifts very dark backgrounds. If the subject fills the frame, Studio may skip shape, background and framing cues. Crop to one subject with space around it or choose the view and representation manually.

A chain accepts **Colors**, **Finish** and **Shape style**. Whole-scene samples supply shared defaults. A manual representation takes precedence over automatic shape suggestions. A target missing from the new input requires reassignment. A crop changes the area measured and the pixels eligible for sharing. A role limits the measurements used. Anyone receiving a thumbnail can see all visible features inside that crop. Reopened projects use their archived samples. To restore pixels outside a saved crop, load the original file again.

## Framing with a reference image

Open **3D view** and try **Camera suggestions**. **Full subject** fits the selection. **Reference framing** uses estimated aspect and fill when a silhouette is measurable. **Cover with title space** leaves a margin. **Central detail**, **Chain contact** and **Hetero group** are close-ups that can crop the structure. Options appear only when supported. A nearby pair of chains or a large hetero group is a geometric hint, with no automatic functional interpretation.

Drag to orbit, right-drag to pan and scroll to zoom. Double-click a point on a coordinate guide to center it. Manual changes and view choices enable **Lock 3D camera**. With the lock on, Blender keeps the direction, roll, target, distance and lens. Changing a reference leaves the view in place. Changing the output aspect ratio can change the visible extent.

Leave the lock off to allow automatic composition. Quick fits the evaluated display meshes after modeling for full-subject and reference views. A surface can cover more pixels than a ribbon at the same camera position. A newly imported structure gets its own guide. A submitted job keeps the camera chosen at submission.

## First design

1. **Launch Studio or Lite.** Open **AI Studio → Model** to create a design from a brief.
2. **Set the planner.** Click **Set up model** or the model name. Open **Workspace settings → Model services**, choose a provider under **Planner**, select the endpoint, enter a key if required, and choose a model ID. A compatible local service can work without a key. Choose a model that can write Blender Python.
3. **Choose the input.** Use **Import structure** for a PDB, mmCIF, MRC or MAP file, or a supported accession. For assemblies, click a chain or **All chains**. For density, set **Isovalue** and **Stride**, then click **Update contour**. Keep the molecular input even if the reference already shows a molecule. MOLVIZ reads coordinates from the selected input file.
4. **Frame the molecule.** Drag to orbit, right-drag to pan and scroll to zoom. Double-click a point on a coordinate guide to center it. For overlapping arms, press **B** or click **Broadside view**. This looks along the shortest principal axis, fits the input into the current frame and leaves its coordinates untouched. Drag to refine the angle or press **0** to return to the starting view. Since 1.2.1, a manual adjustment turns on **Lock 3D camera**. Turn it off after adjusting the view to give the planner control. Another adjustment locks it again. **Open in AI Studio** from Local Studio also transfers the active coordinate view and output size.
5. **Add visual direction.** Write a brief in English or Chinese. You can also use **Choose reference image** with a PNG, JPEG or WebP up to 24 MiB and 32 million pixels. A reference alone can be the brief. For a vision-capable model, enable **Send reference thumbnails** if you want it to see the images. By default the planner receives measured appearance data, including the dominant palette and up to two small, saturated accent colors. These colors come from the image and have no automatic chemical meaning.
6. **Set a limit.** For a first test, select **1280 × 720**, **8 samples**, **2 API calls** and keep **Send previews for review** off. An explicit model ID leaves one request for a possible script repair after the initial generation. Review requires a separate request. A service using model discovery can spend requests on the catalog.
7. **Start the run.** Keep **Review before export** on. Click **Start design** or press **Ctrl + Enter** in the brief. Watch the build and review events. **Cancel job** stops local work. Requests already sent can still incur charges.
8. **Open the results.** Select **Preview**, inspect the proposed versions, then export the one you prefer. Selecting **Final** switches back to the smaller preview for comparison. **Blender** opens the saved scene.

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

**Quick** and **Batch studies** use local measurements. For **MCP**, read [sharing and revocation](MCP.md#choose-what-to-share). The table below covers **Model**.

| Choice | Data sent to the configured service |
|---|---|
| Create or refine | The brief, output framing requirements, structure statistics and reference appearance measurements. Later edits may include earlier instructions, part of the generated program and scene labels. |
| Script repair | The rejected edit or an excerpt, short diagnostics and relevant lines. Repairs use the original edit context. |
| **Send reference thumbnails** | Reduced PNGs stripped of file metadata, in the chosen order. A review can receive these alongside the preview. |
| **Send previews for review** | The review service receives the rendered preview, brief and measurements. The planner receives actionable feedback for the next edit. |
| **Send one detail crop** | If eligible, the last scheduled review also includes one native-resolution region of at most 512 × 512. It goes in the same review request. |
| Render selected version, save files or reuse a script | No model requests. Importing an uncached accession can still contact a public structure archive. |

The prompt omits raw coordinates, local source paths and provider keys. A target chain ID, brief, scene labels, generated code or visible watermark may identify a project. Inspect your selections before sharing. Both image permissions start off. Recheck them after changing references, switching modes, submitting a job, reopening a project, importing a structure or saving settings.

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

### Three rounds of model review

For a guided review in **Model**, select a vision-capable critic or a planner that accepts images. Enable **Send previews for review**. Try **Rounds 3**, **API calls 6** and a fixed model ID for each role. Keep **Review before export** on when you want to make the final choice.

1. The **composition** pass checks coverage, orientation and framing. A camera lock remains in force.
2. The **appearance** pass reviews the selected palette, surface, light and depth cues. It can use the measured changes between versions.
3. The **detail** pass looks for rough edges, missing features and occlusion. With **Send one detail crop** enabled, Studio can add one region from the saved scene to this last planned review. It chooses an area with high edge detail, up to 512 × 512 at output resolution, when the requested long side exceeds 768 pixels and enough time remains.

**Rounds** is an upper bound. Early acceptance, exhausted requests, a time limit, a repeated preview with no improvement or two successive scores below the earlier best can stop the loop. Repairs use the same request budget. A score from 1 to 5 comes from the critic. The best available score wins, with earlier versions winning ties. A missing rating stays unrated. You can select a different version before export. Quick previews have no model rating.

![Draggable comparison between two Cycles previews from a local test service](../images/ai-compare.png)

### Inspect the result

| Action | What it does |
|---|---|
| **Compare** | Choose a reference, a previous version or the available parent preview. Drag the divider. The images keep their aspect ratios. |
| **Preview report** | Read source proximity, ribbon alignment, sightlines, camera lock and differences from each reference. Smaller differences mean a closer match for that measurement. |
| **Detail** | Click an area to render up to 512 × 512 pixels at the requested size with up to eight samples. This local check uses the stored scene without rerunning the program. |
| **Edit color** | Click a surface or the background. Pick a color, optional roughness and scope, then choose **Create edited preview**. The child project keeps the original camera and source. |
| **Code** | Inspect the cumulative `program.py`, the current `edit.py` when available, or a rejected script. |
| **Blender** | Open the archived scene with script auto-execution disabled. Use **Save** to make a working copy before editing externally. |

Expand **Chain checks** in the report. The left number counts nearby samples and the right gives the total for that chain. **Unmatched** means no position could be confirmed. **Partial** means only some could be confirmed. Check whether the design intentionally omitted part of the structure. A shared mesh or an exhausted face-check budget can also affect the result.

For large inputs Studio counts every chain and shows up to 64 rows with the lowest fractions first. It uses chain names from the saved input. An older project can show **Partial record** when the archive has only some rows and no totals for the missing data. Run a new study to measure it again.

Picking uses the evaluated camera ray. **Trace** links a helper-built ribbon face to an anchor. **Nearest atom** is a proximity estimate. For split traces, a matching component on one chain can include several objects. Picking can follow a built-in window through a predominantly transparent area. Custom transparency, motion blur and procedural materials can affect what you see. Check the object and material names before applying an edit.

**Reveal through surfaces** is optional in Quick. With Automatic or Surface selected, it places a feathered transparent window in front of up to four of the largest non-water groups with multiple heavy atoms and adds a little fill light. All geometry stays in place. A group can be a buffer component. Without a compatible surface or group, Studio keeps the ordinary image. The sightline check still treats surfaces as opaque.

### Make a new version

- In **Quick**, change a sample or representation and use **Rebuild local preview**. The new study uses the saved coordinates even when you have imported a different file in the main viewer.
- In **Model**, type a small change such as “Keep the camera and geometry, soften the rim light and warm the background.” Click **Refine version** to start a separate project from the selected scene.
- With a completed project, open **3D view**, reframe and check **Lock 3D camera**. Use **Version actions → Render selected version** for a local render. A prepared MCP grant retains its own submitted camera.
- For an external edit, choose **MCP → Edit the selected scene**. Review the [handoff permissions](MCP.md#choose-what-to-share) before preparing the new project.

## Batch studies

Open **Tools → Batch studies**. Add local files with **Add files**, **Add current structure** or **Add by path**. Select up to 64 distinct files. A whole-scene reference is optional. You can sample an area and choose its channels. Batch studies use all chains of model 1, with independent automatic framing. Choose an appropriate level and stride when using maps.

![Two completed local projects in Batch studies](../images/batch.png)

Keep **Review previews before export** on and click **Create previews**. A failed item leaves later jobs in the queue. **Cancel batch** stops unfinished work and preserves completed projects. Open any successful card to review, edit or export its scene. Check **Library** for earlier batches. Desktop batch studies accept one shared image. The [batch command](CLI.md#batch-studies) accepts up to three whole-scene samples.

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

For this example, run the commands from a [source checkout](https://github.com/KeithTab/MOLVIZ/tree/v1.3.1) with a local build, or set `studio` to the absolute path of your downloaded AppImage. The example uses a reference from the checkout. Each output directory must be new or empty. The CLI renders a final by default for `ai`. Use `--preview-only` to stop for review.

```bash
studio=./dist/current/MOLVIZ-Studio.AppImage
"$studio" --cli ai --quick --input 1MBO --form surface --ink --reveal-hetero \
  --reference src/molviz/evaluation/golden/figure_chains_v1.png \
  --preview-only --resolution 1280 720 --out figures/study
"$studio" --cli ai --export figures/study --version-id v01 \
  --resolution 1920 1080 --samples 32 --out figures/chosen
```

Use `--restyle figures/study --version-id v01` with a new reference to build on the saved coordinates. Use [`--reference-spec`](CLI.md#sample-a-reference) for sample regions and roles. `--detail-review` requires `--review` and a capable image service.

### Configured model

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

Save that configuration as `models.json` in the directory containing your versioned AppImage. Use the desktop settings for direct API key entry or the existing [CLI role configuration](CLI.md#local-agent-and-text-mining) for authenticated services. Each output path must be absent or empty.

```bash
studio=./MOLVIZ-Studio-1.3.1-linux-x86_64.AppImage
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
| `session.json` | Input identity, reference roles, settings, model use, limits, events, version hashes, evidence and selected result |
| `.coordinates.json` | Private local snapshot used to restore the original molecular frame |
| `reference-1.png` to `reference-3.png` | Reduced local copies of the chosen areas for comparison |
| `v01/`, `v02/`, … | Editable Blender scenes, previews, model edits, cumulative Python, scene details and logs |
| `final/` | Final `render.png`, `scene.blend`, `program.py`, `scene.json`, `provenance.json` and render log |
| `rejected-XX.txt` | Diagnostic text from a rejected attempt, when present |

The Python file uses the Studio runtime. Use **Reuse** or `--reuse` to execute it. Opening the Blender project does not require the model or the Python file.

### Geometry and camera helpers

These names are provided to programs in the isolated Blender worker. Request `molviz_context` for the full signatures. Work in the supplied centered coordinate frame.

| Binding | Use |
|---|---|
| `atoms`, `ligands`, `waters` | The default atom selection excludes water. Ligands include non-water hetero atoms and may include ions. Inspect residue names before assigning labels. Water remains available explicitly. |
| `traces`, `bonds`, `bond_pairs` | Backbone segments, deposited serial pairs and the corresponding position pairs for drawing. No bonds are inferred by the helper. |
| `density` | The selected density contour for MRC and MAP inputs. |
| `add_surface(name, centers, material)` | An illustrative envelope. Use `sigma=None` for backbone spacing and `relief=0.6` for fine detail on dense inputs. Use the density input for experimental contours. |
| `add_spheres(name, centers, radius, material)` | One smooth mesh for a group of atoms with a common material. An empty group returns `None`. |
| `add_bonds(name, pairs, radius, material)` | One cylinder mesh for a group of position pairs. |
| `chain_ids`, `secondary`, `modified_atoms` | Ordered polymer keys, trace annotations and modified polymer atoms. Check the annotation method before describing secondary structure. |
| `add_ribbon`, `add_bases` | Build UV ribbons, helix bands, strand arrows and loops. Base plates require complete ring coordinates. |
| `add_ligand`, `reveal_hetero` | Draw non-water groups with explicit bonds or open optional camera-relative surface windows. Missing targets are allowed. |
| `add_contour` | Draw the provided map contour without constructing a backbone. |
| `studio_material`, `linear_color` | Use display hex colors. Try `ink=True` for illustrated edges. Convert to linear RGBA with `linear_color`. |
| `studio_lighting`, `studio_background` | Place lights relative to the camera. Adjust `softness` from 0 to 1 and set an independent background. |
| `scene_parts`, `recolor_parts` | Select or update helper meshes by kind and optional source chain, including split traces. |
| `frame_view`, `frame_geometry` | Choose a supported camera or fit the evaluated display geometry. Locked cameras take priority. |
| `frame_subject(margin=0.1)` | Fit a perspective camera along its current viewing axis. Call after setting rotation and lens. |
| `frame_broadside()` | Fit a planar or branched subject using its principal axes. The axes require at least three non-collinear points. Both camera helpers preserve a locked view. |

The script also receives `scene`, `world`, `camera` and `radius`. For example, a script can group all protein atoms into one surface, then use a second material for a ligand group. A user can request this in the brief without writing any code.

## Execution boundary and scientific limits

Protein annotations use the deposited helix and strand ranges where available. Estimated assignments are labeled separately. The input guide respects trace breaks. Sparse anchor-only surfaces use an illustrative width based on local trace spacing. Full-atom surfaces and density isosurfaces have different meanings. Neither base plates nor a close-up camera establishes a contact or pair.

Source proximity samples the evaluated mesh and source points in both directions. It uses a 4 Å neighborhood. Ribbon alignment compares available ring centers with source anchors within 2.5 Å. A sightline sample checks geometric obstructions at up to 48 non-water hetero positions. These tests cannot verify residue identity or the scientific meaning of a depiction. Review [the validation method](../development/STUDIO_VALIDATION.md) before relying on the measurements.

AI Studio validates Python syntax and permitted operations, then uses a separate Linux [Bubblewrap process](https://github.com/containers/bubblewrap/blob/main/README.md) for scene construction and another for rendering. For an explicit CUDA or OptiX request, Studio also checks for a compatible device before making a model request. The build process sees the selected inputs, read-only runtime resources and a private output area. It has no model keys or external network connection. The renderer reopens the scene with automatic script execution disabled and uses the selected Cycles device. AI Studio refuses to execute generated programs if the isolated worker cannot start. The AppImages include the helper. Source installations need Bubblewrap and a host policy permitting its use.

The archived input mesh, script hashes and proximity checks help detect mistakes. They cannot establish scientific accuracy. A decorative sphere, a color region or an inferred surface may be an artistic choice. Check atom identity, bonds, contacts, scale, selection, labels and any claimed molecular feature against the source before scientific use. Use Local Studio when you require the recipe compiler's representation-specific checks. Treat generated programs and Blender files as untrusted content. [Blender guidance on Python security](https://docs.blender.org/manual/en/latest/advanced/scripting/security.html)

## Troubleshooting

**The result shows a different angle.** In the job folder, check `output/session.json` for `settings.camera` and `output/final/scene.json` for `camera_locked`. A null camera means the run had no requested pose. Reopen the version, set the view and choose **Version actions (…) → Render selected version** to render locally without another model request. In a locked run, `camera_pose` records the requested orbit center and `camera_matrix` records the actual Blender transform. A script can still change the visible geometry. Inspect its object transforms if the camera matches but the molecule appears rotated.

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
