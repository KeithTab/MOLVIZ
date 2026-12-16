# Style lab and recipe v2

**Start with coordinates, a short brief, or an image.** Studio builds an editable set of molecular layers, materials and lights. You can inspect the design before starting Blender. The 19 catalog entries continue to use recipe v1.

This guide covers **Local Studio** and the recipe-based **Tools → Brief planner**. For Blender Python authored directly by a model, see [AI Studio](AI_STUDIO.md).

![Style lab with a triangular sweep on the protein chains in 1LMB and a local reference image](../images/style-lab.png)

## Create a figure

1. In **Local Studio**, import the coordinates and position the camera. Leave **Interactive 3D view** selected to keep a hand-composed view.
2. Open **Style lab**. **Current scene** keeps the active representation, annotations and camera as the starting point. **New composition** starts from the selected data with a new design and bypasses preset retrieval.
3. Optionally choose a reference and adjust **Strength**. Try the brief `Teal ribbon, triangular sweep on chain A residues 6-28, matte finish` on 1MBO. Click **Generate draft**. Changing the prompt or reference requires generating another draft.
4. Open **Materials**, **Layers** or **Lighting** to edit the result. Orbit, pan and zoom the guide to adjust the view. Use **Undo** to reverse an edit or **Reset** to restore the opening recipe and view. **Save JSON** exports the draft.
5. Choose **Apply to scene** and **Render preview**. On the **Figure** tab use **Compare style** to see the rendered palette, background match and tone measurements. Render the full figure when ready.

The interactive guide approximates the finish and uses a reduced mesh budget. Selections that exceed this display budget appear in the Blender render. Inspect the preview for exact materials, annotations, cutaways, depth of field and shadows. Density maps use the recipe camera and a Blender preview.

The local parser recognizes a small English and Chinese vocabulary. Examples include `by chain`, `sequence`, `ribbon`, `trace`, `profile sweep`, `triangular sweep`, `spheres`, `pocket`, `ligand distances`, `envelope`, `matte`, `metallic`, `glossy`, `noise` and hexadecimal colors. A chain or residue interval in a local brief applies to the added layers. Adjust each layer separately in the editor. Free-form language outside this vocabulary works best with a configured planner.

## Layers and source coordinates

Style lab keeps drafts tied to the file and selected model, chain and alternate location shown in the editor. If the coordinate file changes on disk while editing, import it again before generating or rendering a draft.

The base representation remains visible. Each of up to six extra layers has a unique ID, a material and a selection. Lengths use ångströms. Choose protein atoms, Cα anchors, ligand atoms or the residues around a site. Chain and inclusive author residue numbers narrow the selection, including insertion codes. The compiler splits paths at chain breaks, gaps and omitted residues.

| Layer | Geometry and controls |
|---|---|
| Backbone tube | A circular sweep along interpolated Cα positions with a chosen radius |
| Ribbon segment | A flattened sweep with independent width and thickness |
| Custom profile sweep | A convex cross-section, transported along the Cα path with adjustable twist and end scales |
| Atom spheres | Spheres centered on selected atoms with scaled van der Waals radii |
| Gaussian envelope | An illustrative isosurface of summed Gaussian kernels at the selected coordinates, controlled by grid spacing, width and level |
| Distance guides | Dashed segments for the nearest heavy-atom pair per residue within the selected cutoff and count limit |

For a custom profile, choose a starting polygon, select a vertex on the drawing or in the menu, and adjust X and Y. The recipe accepts 3–24 vertices in counterclockwise order within the square from −1 to 1. Keep the origin inside the convex polygon. Twist spans −360° to 360° across each uninterrupted path.

A distance guide records two input serials and the Euclidean distance in `scene.json` under `checks.layers`. It makes no chemical assignment. If the ligand is missing, the protein still renders. Site selections can fall back to a central protein Cα and distance guides are omitted. Inspect `adaptations` and the individual layer notes. The Gaussian envelope is illustrative. Use a measured MRC or CCP4 grid for experimental density.

Limits include 12,000 atoms per sphere layer and one million vertices across the extra layers. Envelopes have separate grid, sample and triangle limits. For a large structure, narrow the selection or increase grid spacing. A standalone map supports contour settings, materials and lighting. Coordinate layers require a coordinate input.

## Materials and lighting

Bind a graph to the main structure, ligand, project details or a specific layer. Several targets can share a graph. **New material** creates a separate finish. **Clear unused** removes graphs without a target. The editor supports up to 12 graphs of 18 nodes each.

| Output | Operations |
|---|---|
| Color | `source` preserves the original palette or element value. `color` sets a solid value. `mix` blends colors. `ramp` maps a factor to two endpoints. |
| Factor | `noise` produces procedural texture. `facing` varies with the viewing angle. |
| Shader | `principled` controls roughness, metallic, coat and opacity. `emission` adds light. `mix_shader` blends two shaders. |

Add an edge tint, procedural noise, a color ramp or edge glow. Expand **Input links** when more than one compatible source exists. The editor excludes connections that would form cycles. **Active shader** changes the output when multiple shaders are available. Reconnecting removes unreachable nodes. Undo restores them. The compiler validates all graph IDs, input types, links and outputs again before creating editable Blender nodes.

In **Lighting**, edit the background gradient, key rotation and tint, light energies, size and view transform. A transparent export keeps the background transparent.

## Reference matching and privacy

Reference images are single-frame PNG, JPEG or WebP files up to 24 MiB and 32 megapixels. Local analysis normalizes orientation, estimates the background at both borders, separates the foreground and quantizes its dominant colors. It estimates contrast, highlights, foreground coverage and left-to-right brightness balance. Strength blends the colors, surface finish and lighting toward those measurements. Dark backgrounds are lifted to a light canvas. This is an approximate appearance transfer. One illustration cannot uniquely determine 3D geometry, shader parameters, lens or lighting.

**Brief planner → Free composition** can render up to three previews and make bounded corrections. In local mode, the valid preview with the smallest appearance distance wins. The distance weights nearest foreground colors at 55%, the two background bands at 20%, contrast at 15% and highlights at 10%. Lower is closer. Coverage is shown for context. Geometry validation is separate, and the aesthetic score stays empty without a reviewer. A configured critic can rank valid previews with the project rubric.

- **Local mode** reads the selected image on this machine. The v2 recipe stores its SHA-256 digest, algorithm, measurements and strength. The original pixels and file path stay out of the recipe. The local planning job records the reference path in its arguments. Reopening a job without the original in memory shows the stored measurements.
- **Plan recipe edits** sends the brief, visual settings, appearance measurements and selection summary to the chosen service. That summary includes chain IDs, residue count and ligand presence. Select **Send a reference thumbnail** separately to share an orientation-corrected PNG stripped of metadata, at most 768 pixels on its longest edge. Visible labels remain visible.
- **Image critic** receives rendered previews and design information when you enable model use in Brief planner. Check the chosen endpoints before sending private work. Downloads of uncached accessions are independent of model settings.

## Automatic adjustments

Inspect **Automatic adjustments** below the Style lab preview, or open the job's **Console log** and `events.jsonl` in Brief planner. A model can send an object keyed by permitted paths or a list such as `[{"path":"stage.key_energy","value":38}]`. Duplicate paths and malformed list entries are rejected. A reviewer may discuss framing, but only permitted changes enter the next preview. The original camera stays locked in free composition.

- **Materials.** Studio removes unused branches, bypasses identical mix inputs and can reconnect a factor when only one is available. An unresolved graph keeps the previous material with the same ID or uses a basic source-color finish for a new ID. A ligand-only selection cannot supply a protein trace. Studio skips that proposed layer and reports the change. Manually edited recipes still undergo strict validation.
- **Correction request.** When a free-design proposal fails validation, Studio may ask the same planner for one replacement. This extra call may be billed. The request uses text, the design context and schema-checked suggestions. It omits the reference pixels. HTTP errors do not trigger a correction request. Review rounds remain limited to the selected maximum.
- **Envelopes.** Assembly starts with the requested spacing. On a grid, sampling or mesh budget error, it tries progressively coarser spacing up to 2.5 Å. The atom selection, Gaussian width and level stay fixed. A larger spacing can soften fine detail. If the coarsest grid still fails, narrow the selection. The preview that first adjusted the grid records both values in `scene.json` under `adaptations`. Reuse the exported `recipe.json` for the actual grid. The original input file stays unchanged.

## Reproduce from the CLI

The following commands run from a source checkout with the project environment active. The reference is a bundled regression image. Substitute a local illustration to test your own style.

```bash
molviz compose --pdb 1MBO --reference src/molviz/evaluation/golden/figure_chains_v1.png \
    --strength 0.85 --brief "Ribbon, triangular sweep on chain A residues 6-28" \
    --out figures/draft.json
molviz render --recipe figures/draft.json --pdb 1MBO --preview --out figures/check
molviz render --recipe figures/check/recipe.json --pdb 1MBO --out figures/final
```

Add `--base hero_v1` or `--base path/to/recipe.json` to restyle an existing design. Omitting `--base` creates a design directly. Add `--model-config PATH` to opt into a planner. Use `--send-reference` only with a planner that accepts images.

```bash
molviz agent --compose --pdb 1MBO --brief "Ribbon with ligand" \
    --reference src/molviz/evaluation/golden/figure_chains_v1.png --max-rounds 3 --out figures/search
molviz eval --suite composition_v2 --out figures/composition-checks.json
```

A reference implies `--compose` in the agent. An explicit model or service setting is required for model use in this mode. The local loop writes each appearance distance to `events.jsonl` and the winning round to `run.json`. For a custom local structure, pass the original coordinate file to `--pdb` when rebuilding a recipe.

## Blender and the exported files

| File | Use |
|---|---|
| `recipe.json` | Full authored resolution, design, selection and requested settings, even for a preview |
| `scene.json` | Effective recipe, selected input, fallbacks, layer counts, measured distances, material assignments and actual render backend |
| `provenance.json` | Input hash, Blender build, exported script and recipe digests, plus reference measurements when present |
| `scene.blend` | Editable Blender scene with the selected layer anchors and a copy of the design program |
| `design.py` | Standalone program for the matching scene, generated from the compiler's fixed operations and validated values |

Open `scene.blend` in Blender 5.3, switch to **Scripting**, select `design.py` in the Text Editor and review it. Run it manually to reapply the optional layer geometry, bound shaders and lights. Try editing a sweep's `twist` or a material's `roughness` in the constants near the top. The program checks the scene identifier and layer anchors. It leaves the base structure and camera in place. Save an edited scene separately. For a new selection or an audited render, change the JSON recipe and compile again.

The text block has auto-run disabled. Model replies can supply only allowlisted JSON edits. Studio rejects executable text in place of a design. The compiler runs locally with the same validation for offline and model-assisted designs. Keep one output directory per shot. MOLVIZ protects edits to generated recipes and scripts when publishing another render.
