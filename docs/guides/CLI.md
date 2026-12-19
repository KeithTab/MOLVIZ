# Command-line guide

Examples use the `molviz` command from the active Linux environment. With the [v1.3.1 AppImage](https://github.com/KeithTab/MOLVIZ/releases/tag/v1.3.1), replace `molviz` with `./MOLVIZ-Studio-1.3.1-linux-x86_64.AppImage --cli` or the corresponding Lite command. For a local build, use `./dist/current/MOLVIZ-Studio.AppImage --cli`. Check `--cli --version` before running the examples.

Run the source verification commands and examples that reference `src/` from the checkout root. Bundled structures accept filenames, and presets accept IDs. Explicit user files take precedence over matching bundled names. Older paths such as `assets/1MBO.pdb` and `recipes/hero_v1.json` still resolve in the CLI.

## Choose an authoring mode

| Command | How it creates the scene |
|---|---|
| `molviz render` | Compile a preset or an existing JSON recipe with the local engine. |
| `molviz compose` | Create an editable v2 recipe from a brief or measured image appearance. |
| `molviz agent` | Select or edit recipes with local rules or configured model roles. |
| `molviz ai` | Generate an editable Blender program locally with `--quick` or use a configured model. Rebuild, refine or export from a previous version. |
| `molviz mcp` | [Prepare a project for an external agent](MCP.md#prepare-a-project-without-the-desktop), serve it over stdio, authorize a reviewed version or revoke a grant. |
| `molviz batch` | Apply shared appearance cues across local files. Each input has its own saved preview and camera. |

## Direct Blender Python

Use Blender 5.3 and Bubblewrap on Linux. The following commands create local designs without a model. Pass an empty or new output directory for each design. Use `--preview-only` to stop before the full render.

```bash
molviz ai --quick --input 1MBO --form surface --ink --reveal-hetero \
    --reference src/molviz/evaluation/golden/figure_chains_v1.png \
    --resolution 1280 720 --samples 8 --preview-only --out figures/proof
molviz ai --restyle figures/proof --version-id v01 --form ribbon \
    --preview-only --out figures/rebuilt
molviz ai --export figures/proof --version-id v01 \
    --resolution 1920 1080 --samples 16 --out figures/selected
```

The `--form` choices are `auto`, `ribbon`, `surface` and `atoms`. A density map uses its own contour. Add `--ink` to `ai --quick`, `ai --restyle` or `batch` for flatter pigments and view-dependent dark edges. For a surface, `--reveal-hetero` can expose up to four multi-atom groups through a transparent window. A missing group leaves the original surface intact. Restyling starts with saved coordinates and newly supplied appearance cues. Reuse runs the existing program against new coordinates.

### Sample a reference

Use `--reference-spec regions.json` with `ai`, `batch` or `mcp prepare`. The file contains an array of samples. Paths are relative to the spec. Crops use normalized `[left, top, width, height]` after orientation, starting at the upper left. Studio rounds boundaries inward to whole pixels. Each area must contain at least 4 × 4 pixels.

```json
[
  {"path": "illustration.png", "region": [0, 0, 0.5, 1], "roles": ["palette"], "target_chain": "A"},
  {"path": "illustration.png", "region": [0.5, 0, 0.5, 1], "roles": ["palette"], "target_chain": "B"},
  {"path": "illustration.png", "roles": ["lighting", "material", "background"]}
]
```

Use `molviz ai --quick --input 1LZH --reference-spec regions.json --preview-only --out figures/regions` with an image beside the spec. The three-sample limit includes any repeated `--reference` arguments. The full set of roles is `palette`, `material`, `representation`, `lighting`, `background`, `depth` and `framing`. Only the first three can target a chain. For a flat canvas patch choose only `background`. A swatch that also supplies the palette is treated as a pigment. Select `representation` to use shape and surface relief cues. A spec cannot grant permission to share an image.

### Model workflow

Supply a planner role with a fixed model ID or a discovery policy. See [AI Studio](AI_STUDIO.md#command-line) for a local service example. Set `--review --rounds 3 --calls 6` for up to three design and critique pairs. Add `--detail-review` to allow a native crop in the final scheduled critique. Use `--preview-only` if a person should choose the version before export.

```bash
molviz ai --input 1MBO --model-config models.json --out figures/first \
    --brief "Create a sculpted blue ribbon on a warm white background" \
    --resolution 1280 720 --samples 8 --calls 2 --minutes 10

molviz ai --export figures/first --version-id v01 --out figures/large \
    --resolution 2400 1600 --samples 32
```

- Use `--input` or `--pdb` with a path or accession. A bundled filename such as `1AKI.cif` or `myoglobin_model.mrc` also works from outside the checkout. Select `--model`, `--chain` and `--altloc` for atomic data. Use `--isovalue` and `--stride` with a density grid. The planner model ID is in `models.json`.
- With a DeepSeek planner, pass `--effort none|low|high|max` to override the configured value for one run. With `--review` and a separately configured DeepSeek critic, `--critic-effort` accepts the same choices. Export and reuse are local. [Effort, limits and image support](AI_STUDIO.md#choose-reasoning-effort)
- Repeat `--reference` for up to three images. Measurements are sent by default. `--send-references` enables thumbnail sharing. `--review` permits preview sharing for visual feedback. Limit work with `--rounds`, `--calls` and `--minutes`. Add `--camera` with an exported pose to lock the view.
- Choose one of `--refine`, `--reuse` or `--export` with a prior AI output directory and `--version-id`. Refinement needs a model and a new instruction or reference. Reuse requires a new input. Reuse and export make zero model calls.
- For a failed initial design with an archived script, use `molviz ai --recover figures/failed/rejected-01.txt --out figures/recovered`. Review the text first. This verifies the original input and validates the script again using the current policy, with zero API calls. [Recovery limits](AI_STUDIO.md#retry-a-failed-design-locally)
- Use a different empty output directory for each run. `session.json` records the selected version, request history and output details. `final/` contains `render.png`, `scene.blend`, `program.py`, scene metadata and provenance. The program relies on Studio's data bindings.

## Batch studies

```bash
molviz batch --input src/molviz/resources/structures/{1MBO.pdb,1AKI.cif,1LMB.pdb} \
    --reference src/molviz/evaluation/golden/hero_v1.png \
    --form auto --resolution 1280 720 --out figures/batch
```

Select 1–64 distinct local files and up to three whole-scene samples. Each project uses model 1, all chains and its own framing. The `--out` directory is a Library workspace. The command prints project paths and statuses, continues past a failed worker, and exits with a failure status if any item failed. Use `--export` to request full renders in addition to the default previews. For maps, pass `--isovalue` and `--stride`. **Ctrl+C** cancels the remaining work and preserves completed results.

## Compose a design

`compose` writes a reusable recipe without starting Blender. The default starts from a new v2 design. Choose an existing recipe with `--base` to preserve a particular representation, annotations and camera. Local reference analysis uses Pillow on the host. [Layers, material nodes and privacy](COMPOSITION.md)

```bash
molviz compose --pdb 1MBO --brief "Matte teal ribbon and ligand distances" --out figures/draft.json
molviz compose --pdb 1MBO --base figures/draft.json --reference src/molviz/evaluation/golden/figure_chains_v1.png \
    --strength 0.8 --out figures/style.json
molviz render --recipe figures/style.json --pdb 1MBO --preview --out figures/check
molviz agent --compose --pdb 1MBO --brief "Triangular sweep residues 6-28" \
    --reference src/molviz/evaluation/golden/figure_chains_v1.png --max-rounds 3 --out figures/search
```

`--strength` is between 0.01 and 1. The agent treats `--reference` as free composition. Without an explicitly chosen service, this mode runs locally, even if `MOLVIZ_MODEL` is set. Use `--model-config` to select services. Enabling a model sends the design context and measurements. `--send-reference` separately authorizes a sanitized thumbnail for the planner. A configured critic receives rendered previews.

## Render a structure

Use `--pdb` for a local coordinate or density file, or for a PDB accession. The file extension selects the input format. Use `--source mmcif` to request mmCIF for an accession. Bundled coordinates and the illustrative density map work offline. New accessions require a connection to RCSB PDB or EMDB.

Ligand presets automatically select one deposited non-water ligand with at least two heavy atoms and retain the same style if none is present. Selection uses the largest heavy-atom count, then the lowest atom serial. Close-ups can focus on a central protein Cα when needed. The effective selection and any adaptation are recorded in `scene.json`. [Selection and framing](DESKTOP.md#project-styles)

```bash
molviz render --recipe figure_chains_v1 --pdb 1LZH --out out/chains
molviz render --recipe figure_sequence_v1 --source mmcif --pdb 1AKI --out out/lysozyme
molviz render --recipe density_model_v1 --pdb myoglobin_model.mrc --out out/map
molviz render --recipe biochemistry_section_v1 --pdb 1MBO --out out/section
molviz render --recipe design_site_macro_v1 --pdb 1AKI.cif --preview --out out/lysozyme-macro
molviz render --recipe bj_ensemble_v1 --pdb 1D3Z.pdb --out out/ubiquitin-models
molviz render --recipe bj_dna_v1 --pdb 1LMB.pdb --out out/dna-complex
```

For another map, set data.isovalue in a copy of density_model_v1.json using the map's actual value range. data.stride controls sampling in voxels. The shipped map is a procedurally calculated Cα density. The map manifest records shape, voxel spacing, axis order, origin and threshold. Nonorthogonal grids are rejected with an actionable error.

### Runtime diagnostics

Both Linux AppImages support `--version` and `--runtime-info`. The latter prints the edition, host geometry implementation and default Blender path. A saved desktop preference can select a different Blender executable for jobs.

```bash
./MOLVIZ-Studio-Lite-1.3.1-linux-x86_64.AppImage --runtime-info
MOLVIZ_GEOMETRY=python molviz render --recipe hero_v1 --pdb 1MBO --preview --out out/portable
```

`MOLVIZ_GEOMETRY` accepts `auto` (default), `native` (require the C++ extension) and `python` (portable geometry). Check `geometry_backend` in `provenance.json` for the Blender process. The independent `--device` setting controls Cycles.

### Renderer and hardware

In a source checkout the launcher uses `.tools/blender-5.3.0-linux-x64/blender`. Set `MOLVIZ_BLENDER` to the full path of an alternate Blender 5.3 executable. [Lite lookup order](DESKTOP.md#studio-lite)

On WSL, Cycles auto mode uses CUDA when available and falls back to CPU. On other systems the order is OptiX, CUDA, then CPU. Select `--device cuda` or `--device optix` to require that backend. The console and `scene.json` report the selected device.

EEVEE uses Blender's graphics backend. On WSLg with a display, Studio tests OpenGL 4.3 before starting EEVEE or the Blender editor. If only Mesa software OpenGL works, the console reports the fallback. Set `LIBGL_ALWAYS_SOFTWARE=0` to keep the default graphics driver or `LIBGL_ALWAYS_SOFTWARE=1` to request software rendering. These graphics settings are independent of Cycles compute device selection.

```bash
nvidia-smi
molviz render --recipe hero_v1 --pdb 1ORC --device cuda --preview --out out/gpu-preview
.tools/blender-5.3.0-linux-x64/blender -b --factory-startup --python-exit-code 1 \
    --python cli.py -- render --recipe hero_v1 --pdb 1ORC.pdb --out out/direct
```

### Files in a render directory

| File | Contents |
|---|---|
| scene.blend | Self-contained geometry, materials, camera, lights and render settings |
| render.png | Full-resolution still |
| preview.png | Aspect-preserving preview, up to 640 × 360 |
| scene.json | Effective recipe, geometry checks, bounds in ångströms, centering translation, camera, lights, backend and measured render time |
| provenance.json | Recipe attribution and license, original input filename and SHA-256, Blender version and build |
| recipe.json | Full authored settings for a v2 design, including the intended final resolution |
| design.py | Generated v2 Blender script for the matching scene, embedded with auto-run disabled |

The cartoon uses a Cα-distance heuristic for helix/loop assignment. Ball-and-stick glyphs represent deposited connectivity with a single bond width. The van der Waals representation uses atomic spheres. Use a dedicated output directory per shot. A preview-only render publishes the preview and its scene. Reusing a managed full-render directory for a preview replaces that generation, including its old render.png. Use a different directory to retain both. Inspect the [recipe schema](../../src/molviz/resources/schemas/recipe.json) and the exported `scene.json` for the available fields.

## Local agent and text mining

The examples in this section use the recipe workflow. In preset mode, the local agent retrieves from the library, checks structure compatibility, renders a preview, runs the hard checks and exports the selected recipe. A run directory holds events.jsonl, round-N previews, run.json and final/. Without a critic, the visual score is pending. The free planner can still use the measured reference distance to select the closest preview.

The planner receives the brief, candidate recipes and editable fields. The critic receives the brief, selected recipe, rubric and rendered PNG. Each role can use its own model and endpoint. The selected provider and model IDs appear in run.json. The compiler, source checks and final Blender render run on the workstation.

Set `"follow_latest": true` in a role object in place of its model ID to resolve the newest dated catalog entry for that role at job startup. Providers without creation dates can use an explicit model ID or a vendor-supplied rolling alias.

| --provider | Protocol | Default credential variable |
|---|---|---|
| compatible | OpenAI-compatible Chat Completions, defaulting to local Ollama at http://127.0.0.1:11434/v1 | MOLVIZ_API_KEY, optional |
| openai | OpenAI Chat Completions | OPENAI_API_KEY |
| deepseek | DeepSeek's Chat Completions endpoint | DEEPSEEK_API_KEY |
| anthropic | Anthropic Messages | ANTHROPIC_API_KEY |
| gemini | Gemini Developer API generateContent | GEMINI_API_KEY |

DeepSeek roles support the optional JSON field `"reasoning_effort": "high"`. Accepted values are `none` (Off), `low`, `high` and `max`. Each role can have a different value. The CLI accepts `--effort` on `ai`, `agent` and `compose`, and `--critic-effort` on `ai` and `agent` for a separately configured critic. The options apply to this invocation only. Other providers reject these DeepSeek-specific settings before generation.

**One model for both roles.** The shared model must accept PNG input and produce JSON. Existing MOLVIZ_ENDPOINT and MOLVIZ_MODEL settings still work. A custom OpenAI-compatible host can be supplied with --provider compatible and --endpoint.

Run the following example from the source checkout with `DEEPSEEK_API_KEY` available to the CLI. It shares a metadata-free thumbnail of a bundled example image and up to two rendered previews. The planner accepts an empty brief when a reference is present. An invalid proposal can trigger one extra text request. Inspect `events.jsonl` for [automatic adjustments](COMPOSITION.md#automatic-adjustments).

```bash
molviz agent --provider deepseek --model deepseek-flash --pdb 1MBO \
    --reference src/molviz/evaluation/golden/figure_chains_v1.png --send-reference \
    --max-rounds 2 --out out/vision
```

For an image-capable local endpoint, set the model and base URL explicitly.

```bash
molviz agent --model gemma3:4b --endpoint http://127.0.0.1:11434/v1 \
    --brief 'Show the two chains of 1LZH, color by chain' --out out/model-agent
```

**Text planner only.** With DEEPSEEK_API_KEY set in the environment, this command asks DeepSeek to select and parameterize a recipe, renders locally, and leaves the vision score pending.

```bash
molviz agent --provider deepseek --model deepseek-flash --planner-only \
    --brief 'Highlight the heme in 1MBO' --out out/planner-only
```

**Different models for each role.** The supplied example uses DeepSeek for planning and a local Ollama server with gemma3:4b for the critic. Set DEEPSEEK_API_KEY and start the local service with that model available before running the example. Edit the provider and model fields to use models available to you. [Example configuration](../../src/molviz/resources/templates/models.example.json)

```bash
molviz agent --model-config src/molviz/resources/templates/models.example.json --max-rounds 3 \
    --brief 'Highlight the heme in 1MBO' --out out/split-models
```

The JSON file accepts planner and critic objects. Each object requires a model ID and optionally sets provider, endpoint (the protocol's base URL), and api_key_env (the name of a credential variable). An omitted or null planner uses the local rules. An omitted or null critic skips model scoring. The file supplies both roles independently of shared-model environment settings. A custom proxy for a named vendor can select its own credential via api_key_env. The critic must support images. Vision scores are validated against the fixed rubric, and the loop retains the highest-scoring valid preview across at most three rounds.

Studio accepts keys directly in **Workspace settings → Model services**. For an integration that already holds credentials in memory, pass `--model-config FILE --model-keys-stdin` and send a JSON object on standard input, keyed by `planner` and/or `critic`. A supplied key takes precedence for that role. [Desktop model settings](DESKTOP.md#files-and-model-settings)

The vendor references describe the request formats and current model IDs. [OpenAI Chat Completions](https://platform.openai.com/docs/api-reference/chat/create) · [DeepSeek API](https://api-docs.deepseek.com/) · [Anthropic Messages](https://platform.claude.com/docs/en/api/messages/create) · [Gemini generateContent](https://ai.google.dev/api/generate-content) · [Ollama Gemma 3](https://ollama.com/library/gemma3:4b)

Text mining consumes local method notes associated with the two specified tutorial sources. It recognizes style instructions and explicit recipe fields in steps, parameter tables and fenced assignments. It exports a schema-valid candidate, preview and method.json with line references and validation results. Promotion to the recipe library requires review.

```bash
molviz mine --text src/molviz/resources/templates/IMPORT_METHOD.md --template hero_v1 \
    --source-url https://bradyajohnston.github.io/MolecularNodes/tutorials/importing.html \
    --pdb 1AKI.cif --out out/mining
```

## Verification

Run `python -m molviz.evaluation.studio_matrix --out out/studio-matrix` in the project environment for 15 offline AI Studio checks. Choose a new directory. [Method, evidence and limitations](../development/STUDIO_VALIDATION.md).

```bash
.tools/blender-5.3.0-linux-x64/5.3/python/bin/python3.13 src/molviz/evaluation/map_checks.py
molviz eval --suite briefs_v1 --out out/eval_report.json
molviz eval --suite composition_v2 --out out/composition-checks.json
molviz eval --suite first_pass --out out/first_pass.json
molviz eval --suite agent_briefs --out out/agent-benchmark.json
python -m molviz.evaluation.model_contract
```

`composition_v2` renders six cases spanning all six layer builders, nine node operations, a missing ligand, mmCIF, density, DNA and a sectioned surface. It checks each saved scene and replays a freshly generated program on a deliberately altered, temporary in-memory copy. The report contains the actual renderer backend and per-layer results.

`briefs_v1` recompiles all 19 recipes, reopens their scenes and audits molecular geometry. The nine basic presets have 7 × 7-window RGB SSIM references. The six Luminous Lab styles use composition, alpha coverage or molecular visibility checks. The four Brady Johnston styles compare paired renders with their project-specific geometry visible and hidden. `first_pass` evaluates preassigned briefs separately from tuned recipe images. The historical scorecards in [first_pass_reviews.json](../../src/molviz/evaluation/first_pass_reviews.json) apply to the earlier rendered images. Supply a larger assignment set with --briefs and paired human scorecards with --human-reviews. `agent_briefs` measures bilingual local retrieval and actual preview compilation. `python -m molviz.evaluation.model_contract` checks real renders with scripted model replies.
