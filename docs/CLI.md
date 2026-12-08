# Command-line guide

Examples below use `molviz` from the active project environment. With the standalone desktop release, replace `molviz` with `./MOLVIZ-Studio-0.11.0-linux-x86_64.AppImage --cli`. Run the source verification scripts from the project root.

## Render a structure

Use `--pdb` for a local coordinate or density file, or for a PDB accession. The file extension selects the input format. Use `--source mmcif` to request mmCIF for an accession. Bundled coordinates and the illustrative density map work offline. New accessions require a connection to RCSB PDB or EMDB.

Ligand presets automatically select one deposited non-water ligand with at least two heavy atoms and retain the same style if none is present. Selection uses the largest heavy-atom count, then the lowest atom serial. Close-ups can focus on a central protein Cα when needed. The effective selection and any adaptation are recorded in `scene.json`. [Selection and framing](DESKTOP.md#project-styles)

```bash
molviz render --recipe figure_chains_v1 --pdb 1LZH --out out/chains
molviz render --recipe figure_sequence_v1 --source mmcif --pdb 1AKI --out out/lysozyme
molviz render --recipe density_model_v1 --pdb assets/myoglobin_model.mrc --out out/map
molviz render --recipe biochemistry_section_v1 --pdb 1MBO --out out/section
molviz render --recipe design_site_macro_v1 --pdb assets/1AKI.cif --preview --out out/lysozyme-macro
molviz render --recipe bj_ensemble_v1 --pdb assets/1D3Z.pdb --out out/ubiquitin-models
molviz render --recipe bj_dna_v1 --pdb assets/1LMB.pdb --out out/dna-complex
```

For another map, set data.isovalue in a copy of density_model_v1.json using the map's actual value range. data.stride controls sampling in voxels. The shipped map is a procedurally calculated Cα density. The map manifest records shape, voxel spacing, axis order, origin and threshold. Nonorthogonal grids are rejected with an actionable error.

### Renderer and hardware

In a source checkout the launcher selects `.tools/blender-5.3.0-linux-x64/blender`. Override the path with MOLVIZ_BLENDER. On WSL, Cycles auto mode uses CUDA when available and falls back to CPU. On other systems the order is OptiX, CUDA, then CPU. Select `--device cuda` or `--device optix` to require that backend. The console and scene.json report the selected device. EEVEE uses Blender's graphics backend.

```bash
nvidia-smi
molviz render --recipe hero_v1 --pdb 1ORC --device optix --preview --out out/gpu-preview
.tools/blender-5.3.0-linux-x64/blender -b --factory-startup --python-exit-code 1 \
    --python cli.py -- render --recipe recipes/hero_v1.json --pdb assets/1ORC.pdb --out out/direct
```

### Files in a render directory

| File | Contents |
|---|---|
| scene.blend | Self-contained geometry, materials, camera, lights and render settings |
| render.png | Full-resolution still |
| preview.png | Aspect-preserving preview, up to 640 × 360 |
| scene.json | Effective recipe, geometry checks, bounds in ångströms, centering translation, camera, lights, backend and measured render time |
| provenance.json | Recipe attribution and license, original input filename and SHA-256, Blender version and build |

The cartoon uses a Cα-distance heuristic for helix/loop assignment. Ball-and-stick glyphs represent deposited connectivity with a single bond width. The van der Waals representation uses atomic spheres. Use a dedicated output directory per shot. A preview-only render publishes the preview and its scene. Reusing a managed full-render directory for a preview replaces that generation, including its old render.png. Use a different directory to retain both. Recipe names, recipes/schema.json and exported scene.json are inspectable JSON.

## Local agent and text mining

Without a configured model, the agent retrieves from the local library, checks structure compatibility, renders a preview, runs the hard checks and exports the selected recipe. A run directory holds events.jsonl, round-N previews, run.json and final/. In this mode the visual score is pending.

The planner receives the brief, candidate recipes and editable fields. The critic receives the brief, selected recipe, rubric and rendered PNG. Each role can use its own model and endpoint. The selected provider and model IDs appear in run.json. The compiler, source checks and final Blender render run on the workstation.

Set `"follow_latest": true` in a role object in place of its model ID to resolve the newest dated catalog entry for that role at job startup. Providers without creation dates can use an explicit model ID or a vendor-supplied rolling alias.

| --provider | Protocol | Default credential variable |
|---|---|---|
| compatible | OpenAI-compatible Chat Completions, defaulting to local Ollama at http://127.0.0.1:11434/v1 | MOLVIZ_API_KEY, optional |
| openai | OpenAI Chat Completions | OPENAI_API_KEY |
| deepseek | DeepSeek's Chat Completions endpoint | DEEPSEEK_API_KEY |
| anthropic | Anthropic Messages | ANTHROPIC_API_KEY |
| gemini | Gemini Developer API generateContent | GEMINI_API_KEY |

**One model for both roles.** The shared model must accept PNG input and produce JSON. Existing MOLVIZ_ENDPOINT and MOLVIZ_MODEL settings still work. A custom OpenAI-compatible host can be supplied with --provider compatible and --endpoint.

```bash
molviz agent --model gemma3:4b --endpoint http://127.0.0.1:11434/v1 \
    --brief 'Show the two chains of 1LZH, color by chain' --out out/model-agent
```

**Text planner only.** With DEEPSEEK_API_KEY set in the environment, this command asks DeepSeek to select and parameterize a recipe, renders locally, and leaves the vision score pending.

```bash
molviz agent --provider deepseek --model deepseek-flash --planner-only \
    --brief 'Highlight the heme in 1MBO' --out out/planner-only
```

**Different models for each role.** The supplied example uses DeepSeek for planning and a local Ollama server with gemma3:4b for the critic. Set DEEPSEEK_API_KEY and start the local service with that model available before running the example. Edit the provider and model fields to use models available to you. [Example configuration](../agent/models.example.json)

```bash
molviz agent --model-config agent/models.example.json --max-rounds 3 \
    --brief 'Highlight the heme in 1MBO' --out out/split-models
```

The JSON file accepts planner and critic objects. Each object requires a model ID and optionally sets provider, endpoint (the protocol's base URL), and api_key_env (the name of a credential variable). An omitted or null planner uses the local rules. An omitted or null critic skips model scoring. The file supplies both roles independently of shared-model environment settings. A custom proxy for a named vendor can select its own credential via api_key_env. The critic must support images. Vision scores are validated against the fixed rubric, and the loop retains the highest-scoring valid preview across at most three rounds.

Studio accepts keys directly in **Brief planner → Model services**. For an integration that already holds credentials in memory, pass `--model-config FILE --model-keys-stdin` and send a JSON object on standard input, keyed by `planner` and/or `critic`. A supplied key takes precedence for that role. [Desktop model settings](DESKTOP.md#files-and-model-settings)

The vendor references describe the request formats and current model IDs. [OpenAI Chat Completions](https://platform.openai.com/docs/api-reference/chat/create) · [DeepSeek API](https://api-docs.deepseek.com/) · [Anthropic Messages](https://platform.claude.com/docs/en/api/messages/create) · [Gemini generateContent](https://ai.google.dev/api/generate-content) · [Ollama Gemma 3](https://ollama.com/library/gemma3:4b)

Text mining consumes local method notes associated with the two specified tutorial sources. It recognizes style instructions and explicit recipe fields in steps, parameter tables and fenced assignments. It exports a schema-valid candidate, preview and method.json with line references and validation results. Promotion to the recipe library requires review.

```bash
molviz mine --text docs/tutorials/IMPORT_METHOD.md --template hero_v1 \
    --source-url https://bradyajohnston.github.io/MolecularNodes/tutorials/importing.html \
    --pdb assets/1AKI.cif --out out/mining
```

## Verification

```bash
python -m pytest -q
.tools/blender-5.3.0-linux-x64/5.3/python/bin/python3.13 eval/map_checks.py
molviz eval --suite briefs_v1 --out out/eval_report.json
molviz eval --suite first_pass --out out/first_pass.json
molviz eval --suite agent_briefs --out out/agent-benchmark.json
python eval/model_contract.py
```

`briefs_v1` recompiles all 19 recipes, reopens their scenes and audits molecular geometry. The nine basic presets have 7 × 7-window RGB SSIM references. The six Luminous Lab styles use composition, alpha coverage or molecular visibility checks. The four Brady Johnston styles compare paired renders with their project-specific geometry visible and hidden. `first_pass` evaluates preassigned briefs separately from tuned recipe images. The historical scorecards in eval/first_pass_reviews.json apply to the earlier rendered images. Supply a larger assignment set with --briefs and paired human scorecards with --human-reviews. `agent_briefs` measures bilingual local retrieval and actual preview compilation. model_contract.py exercises real renders with clearly scripted model replies.
