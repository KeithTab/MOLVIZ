# MOLVIZ Studio User Guide

[**Version 1.3.1 · Linux x86_64 and WSLg**](https://github.com/KeithTab/MOLVIZ/releases/tag/v1.3.1)

To work directly from a picture, start with [27 Quick study](#27-match-a-reference-locally). For a reproducible preset render, follow [01](#01-choose-a-linux-edition) through [03](#03-render-your-first-figure).

[Illustrated PDF](USER_GUIDE.pdf) · [AI Studio](AI_STUDIO.md) · [Desktop reference](DESKTOP.md) · [CLI reference](CLI.md)

Start with the bundled myoglobin structure, move the camera and export an editable Blender scene. Then use a two-chain render as a reference for a new figure. The exercises use bundled data and local tools. External model services are optional.

The PDF includes a visual index of all 19 presets and the finished cover example. The steps use the English labels shown in the desktop app.

## Contents

**Get started**

[01 Choose a Linux edition](#01-choose-a-linux-edition) · [02 Find your way around](#02-find-your-way-around) · [03 Render your first figure](#03-render-your-first-figure)

**Camera and output**

[04 Import coordinates](#04-import-coordinates) · [05 Control the camera](#05-control-the-camera) · [06 Keep a view across renders](#06-keep-a-view-across-renders) · [07 Choose quality and device](#07-choose-quality-and-device)

**Presets and selections**

[08 Basic modeling](#08-basic-modeling) · [09 Luminous Lab](#09-luminous-lab) · [10 Brady Johnston](#10-brady-johnston) · [11 Check a ligand or site](#11-check-a-ligand-or-site) · [12 Render a density map](#12-render-a-density-map) · [13 Recreate the PDF cover](#13-recreate-the-pdf-cover)

**Style lab**

[14 Start from a reference image](#14-start-from-a-reference-image) · [15 Build and select layers](#15-build-and-select-layers) · [16 Edit material connections](#16-edit-material-connections) · [17 Light and compare the result](#17-light-and-compare-the-result)

**Planning and review**

[18 Plan a figure locally](#18-plan-a-figure-locally) · [19 Connect model services](#19-connect-model-services) · [20 Extract a method from notes](#20-extract-a-method-from-notes) · [21 Run an evaluation](#21-run-an-evaluation)

**Save and reproduce**

[22 Find and restore a job](#22-find-and-restore-a-job) · [23 Continue in Blender](#23-continue-in-blender) · [24 Repeat from the terminal](#24-repeat-from-the-terminal) · [25 Fix common problems](#25-fix-common-problems) · [26 Check and archive a figure](#26-check-and-archive-a-figure)

**AI Studio and batches**

[27 Match a reference locally](#27-match-a-reference-locally) · [28 Review a model or agent design](#28-review-a-model-or-agent-design) · [29 Render a series](#29-render-a-series)

## 01 Choose a Linux edition

Choose one AppImage for your computer. Both editions contain the same desktop, presets, offline inputs, reference reader and command-line tools. You can start the app without installing Python, Conda or a compiler.

| Edition | Approximate size | Choose it when |
|---|---:|---|
| Studio | 468 MiB | You want one file with Blender 5.3.0 included. |
| Studio Lite | 102 MiB | You already have the Linux version of Blender 5.3. |

### First launch

1. Download one AppImage and `SHA256SUMS` from the [v1.3.1 release](https://github.com/KeithTab/MOLVIZ/releases/tag/v1.3.1). Put both files in a persistent Linux folder. [Check the download](DESKTOP.md#standalone-linux-executable) before launching.
2. In the file manager, open **Properties → Permissions** and allow execution as a program. Double-click the AppImage in a graphical Linux session or WSLg.
3. Look for **Local Studio** and the myoglobin ribbon. Open the gear at the top right and check **Workspace directory**. Choose a writable folder with space for images and Blender scenes. The initial location is `~/Documents/MOLVIZ`.
4. In Studio, leave **Blender executable** blank to use the bundled engine. In Lite, inspect **Default**. If needed, select the actual `blender` executable inside the 5.3 installation. Click **Save settings**.

> **Moving Lite to a new machine?** Lite needs a working Blender 5.3 path there. If the path links to a development checkout, moving that checkout can break the link. Select the new executable in the gear menu.

### Optional terminal launch

Run these commands beside the executable. For Lite, substitute the Lite filename on the first line.

```bash
studio=./MOLVIZ-Studio-1.3.1-linux-x86_64.AppImage
chmod +x "$studio"
"$studio" --runtime-info
"$studio"
```

Use Linux x86_64 with glibc 2.35 or newer. Without FUSE the runtime extracts on first launch. Allow about 1.5 GiB of temporary space for Studio or 512 MiB for Lite. The host supplies the display and graphics drivers.

## 02 Find your way around

Open **Local Studio**. The center is the camera frame. The right side is the **Inspector**. The lower strip holds the **Preset library**. A small window may show icons in place of text. Hover over an icon to see its name.

![Local Studio with 1MBO, the camera toolbar, preset strip and Inspector](../images/studio.png)

### Read the window from the inside out

- **3D view** is the interactive guide. The blue and violet ribbon helps you compose. Blender applies the final shaders, annotations, cuts, lighting and shadows.
- **Figure** displays the selected rendered PNG. Moving the camera or changing a color leaves that image unchanged until you render again.
- **Inspector** shows the current input, active preset or composition, **Style lab**, camera mode and output settings. The code icon at the top opens the **Recipe editor**.
- **Preset library** changes the scene design. Select a collection, then a card. **Browse all** searches by name, ID, series or collection.
- **Run output** appears beside **3D view** after a job starts. While a job is running or has failed, the same button can show its status.

### Other workspaces

Choose **AI Studio** for a local Quick study, a model design or a handoff to an external client. **Tools** contains Batch studies, Brief planner, Method mining and Evaluation. Reopen earlier work in **Library**. The gear controls file locations and model services.

> A **preset** is a starting design. A **recipe** is the JSON description of a scene. A **job** is one execution with its own saved files and log.

## 03 Render your first figure

Make a complete image using the bundled **1MBO** structure. This exercise runs offline and needs no API key.

### Make a small proof

1. Open **Local Studio**. For a fresh start choose **Import structure**, enter `1MBO`, set **Source format** to **PDB** and click **Load structure**.
2. Choose **Basic modeling → Protein portrait**. On the default selection the Inspector shows **153 residues**, **1 chain** and **1,601 atoms**. If a previous selection persists, restore the fields in [04](#04-import-coordinates).
3. Set **Camera** to **Interactive 3D view**. Choose **Cycles**, **Automatic**, **12** samples and **1920 × 1080**. Leave the opening view unchanged for this first check.
4. Click **Render preview** once. Wait for **Figure** to open. Check the filename `preview.png` and the dimensions **640 × 360**. Click the image to enlarge it. **Fit** shows the whole image and **1:1** inspects pixel detail.

![Protein portrait of the bundled 1MBO structure](../../src/molviz/evaluation/golden/hero_v1.png)

### Export the full figure

5. Close the viewer, return to **3D view** and click **Render figure**. Wait for `render.png` at **1920 × 1080**.
6. Choose **Run output → Open folder**. Open the `output/` subfolder. Copy `render.png` for your figure and keep `scene.blend` if you want to edit the scene.

> **Check the job you opened.** Preview and full render create separate desktop jobs. The full job also contains a small `preview.png`. Use its `render.png` for the full-resolution file. If a render fails, open the status button and expand **Console log**.

## 04 Import coordinates

### Load an accession or a local file

1. Choose **Import structure** in the top bar. Select the existing text in **PDB accession or local file** and replace it with `1LMB`. The last character is the letter B.
2. Choose **PDB**, then **Load structure**. For a local file, use the folder button or paste its absolute Linux path. Choose **Detect automatically**.
3. Confirm the file and counts in the Inspector. Expand **Selection details** if shown.

| Input | How to open it |
|---|---|
| PDB | Choose a `.pdb` or `.ent` file, or enter a four-character ID such as `1MBO`. |
| mmCIF | Choose `.cif` or `.mmcif`. For an accession choose **mmCIF** explicitly. Try `1AKI` to see 129 residues. |
| Density | Select an uncompressed `.mrc` or `.map` file, or enter an EMDB ID beginning with `EMD-`. Follow [12](#12-render-a-density-map). |

Studio uses bundled or cached data first. New accessions need a connection. Match the bundled format for offline use. Reimport a file after editing it.

### Select one chain or model

Open the code icon **Edit recipe JSON** in the Inspector. Within `data`, locate these fields. Keep the other fields intact.

| Field | Meaning |
|---|---|
| `chain` | `"*"` selects all chains. Use an exact chain ID such as `"A"` on 1MBO. Numeric chain IDs are strings too. |
| `model` | The deposited model number. Start with `1`. On `1D3Z` try `2` to use a different reference model. |
| `altloc` | Alternate location identifier. `"A"` includes unmarked positions and the A alternative. |

Choose **Apply recipe**. For the next exercise, return to all chains, model 1 and alternate location A. Reimport `1LMB` if necessary.

> **Check the selection before changing presets.** Coordinate presets reuse the current file and selection. Import each example explicitly.

## 05 Control the camera

Set **Inspector → Render settings → Output** to the aspect ratio you want. Return to **3D view** and choose **Camera → Interactive 3D view**. Work inside the camera frame. The toolbar below it displays the current zoom.

| Action | Mouse or toolbar | Key |
|---|---|---|
| Orbit | Select Orbit and drag with the left button. | `O` |
| Pan | Drag with the right or middle button. Pan mode also accepts the left button. | `P` |
| Roll | Hold Shift and drag horizontally. | Shift + drag |
| Zoom | Scroll or click the minus and plus buttons. | `-` or `+` |
| Center | Double-click near a visible backbone or ligand anchor. Look for the name in the confirmation. | Double-click |
| Fit structure | Restore the starting camera of the current recipe. | `0` |
| Focus mode | Expand the frame using the icon beside **Figure**. Press it again to exit. | Esc exits |

If a shortcut is typing into a field, click the viewport first. The **?** button opens the control list.

### Practice a close-up

1. Orbit until the feature you want to emphasize is visible. Double-click a nearby anchor to change the pivot. Check the displayed residue name, especially when atoms overlap in projection.
2. Zoom in, then pan to leave room for a label. Roll the view to level the main axis. Focus mode hides the surrounding controls while you work.
3. Press `0` to return to the starting view. Click **Zoom out** once from 100%. The readout should be **86%**.

> **Camera choice matters.** Interactive mode passes the displayed pose to Blender. **Preset camera** applies the camera in the recipe. Moving the 3D view switches back to interactive mode. For a preset's automatic layout, choose **Preset camera** after the last movement.

## 06 Keep a view across renders

This exercise uses a protein–DNA complex to check that a camera adjustment survives a preset change. You should get a small proof and a full figure with matching framing.

1. Choose **Basic modeling → Protein portrait**. Import `1LMB` as PDB with all chains. Start at **1920 × 1080**.
2. In **3D view**, press `0` and click **Zoom out** once. Confirm **86%** before changing presets. You can also orbit or pan to compose your own angle.
3. Select **Brady Johnston → DNA base rails**. Confirm **Interactive 3D view**. The zoom can change to **70%** here because each preset measures it against a different starting camera. Check the frame.
4. Choose **Render preview**, inspect the result, then return to **3D view**. Without moving the camera, choose **Render figure**.
5. Open the final job's `scene.json`. Under `checks.project`, this bundled example reports **40 DNA sugars**, **40 base plates** and strands `1` and `2`. The protein contributes **179 residues**.

### What should stay the same?

Compare the orientation, placement of the two DNA strands and margins. For an exact check, compare `camera_matrix` in the two jobs' `scene.json` files. The preview and final image have different pixel dimensions. When the aspect ratio is the same, the camera should agree.

Studio can keep your pose while you change presets on the same unchanged file, model, chain and alternate location. A fresh import or changed selection can reset it. A new card may also change the output aspect ratio. Confirm the frame again after selecting a portrait or square format.

> **Save the shot before moving on.** A submitted job records the interactive camera. Use the job's `recipe.json` to retain it. The general JSON editor shows the current recipe and can omit a camera movement that you have not yet submitted.

## 07 Choose quality and device

The three most useful checks before a long render are the frame, the engine and the requested output size. Open **Inspector → Render settings**.

### Output and samples

| Goal | Suggested starting point |
|---|---|
| Wide figure or slide | **1920 × 1080**. Use **3840 × 2160** when you need more pixels and the recipe allows it. |
| Square panel | **1600 × 1600**. Recheck both edges after changing the aspect ratio. |
| Portrait | **1200 × 1600** or **1080 × 1920**. Leave space for titles in the intended crop. |
| Fast proof | Start with the preset sample count, often **12**, and click **Render preview**. |
| Grain in a Cycles image | Compare the same shot at **32** samples, then **64** if needed. Higher settings usually take longer. |

The available sizes and sample bounds depend on the recipe. A preview preserves aspect ratio within **640 × 360**, so a square preview is **360 × 360**. The final render uses **Output**. Check fine labels and outlines on the full file.

### Engine and compute device

- **Cycles → Automatic** tries CUDA on WSL. On other Linux systems it tries OptiX, then CUDA. If no compatible device is available, the job can run on CPU.
- **Cycles → CUDA** requires a compatible NVIDIA device. This is the direct check for an RTX 3060 on WSL. Select **CPU** to isolate a device issue. A forced **OptiX** selection requires a working OptiX runtime.
- **EEVEE** uses a graphics context and disables the Cycles device menu. **Contact shadow** locks the engine to Cycles. On WSLg, the Blender editor or EEVEE may use slower Mesa software OpenGL.

> **Verify the device used for this image.** Expand **Run output → Console log** or inspect `backend` and `devices` in `scene.json`. The value `geometry_backend` in `provenance.json` identifies the C++ or Python mesh code. The green **Local engine** indicator does not identify a GPU.

## 08 Basic modeling

Use **Basic modeling** when the main question concerns the fold, chains, residue order, a ligand or a surface. Click **Browse all**, type a title or recipe ID, and click the card. The Inspector should show the chosen preset.

| Preset | Input | What to look for | Recipe ID |
|---|---|---|---|
| Protein portrait | 1MBO | A single-color cartoon for the overall fold. | `hero_v1` |
| Chain assembly | 1LZH | Two distinct colors separate the deposited chains. | `figure_chains_v1` |
| Secondary structure | 1MBO | Helix-like stretches contrast with loops. | `figure_secondary_v1` |
| Sequence gradient | 1MBO | Color progresses along the backbone. | `figure_sequence_v1` |
| Ribbon topology | 1ORC | A flat ribbon makes turns easier to follow. | `ribbon_topology_v1` |
| Ligand elements | 1MBO | Element-colored atoms highlight one ligand. | `pocket_cpk_v1` |
| Residue callout | 1MBO | A label identifies a central Cα residue. | `pocket_residue_v1` |
| Van der Waals surface | 1ORC | Atomic spheres show the space-filling shape. | `figure_vdw_v1` |
| Density contour | Bundled map | An isosurface shows one density level. | `density_model_v1` |

### Make a matched pair

Import `1MBO`. Select **Secondary structure**, move the view slightly and make a preview. Choose **Sequence gradient** without reimporting. Check the frame and render again. Open **Library** and compare the two previews. Change only the color scheme when your goal is to compare color encodings.

> **Interpret the colors carefully.** The cartoon uses Cα geometry to distinguish helix-like segments and loops. A sequence gradient shows order along the chain. Neither color scheme establishes a measured property such as flexibility.

## 09 Luminous Lab

Choose **Luminous Lab** at the bottom of **Local Studio**. Use the series filter to narrow the cards. For the compositions below, choose **Preset camera** and render a preview before adjusting the view.

| Preset | Input | What to look for | Recipe ID |
|---|---|---|---|
| Journal cover | 1MBO | A portrait with room at the top for a title and depth of field around the focus. | `design_cover_v1` |
| Active-site macro | 1MBO | A close view with a cut toward the camera. Surface color encodes distance to the site reference. | `design_site_macro_v1` |
| Outlined plate | 1ORC | A transparent PNG with an external contour for placement over a page. | `chemistry_plate_v1` |
| Contact shadow | 1ORC | A transparent plate with a soft grounding shadow. Use Cycles. | `chemistry_shadow_v1` |
| Section material | 1MBO | A capped, cool-toned section with a warm ligand accent when present. | `biochemistry_section_v1` |
| Fold inside surface | 1ORC | A surface cut reveals the intact cartoon inside. | `biochemistry_inner_fold_v1` |

### Choose a series

- **Design** pairs Journal cover with Active-site macro. The macro uses a 130 mm lens and deliberately cuts off the outer protein. Its color scale refers to distance in ångströms from the ligand centroid or fallback Cα.
- **Blender for Chemists** pairs Outlined plate with Contact shadow. Check the PNG on both white and colored backgrounds to inspect its alpha edge.
- **Blender for Biochemists** pairs Section material with Fold inside surface. Change the viewpoint, then preview again to see how the cut follows the viewing direction.

> **If the close-up looks like a portrait,** check for a carried-over manual view. Choose **Preset camera** after changing cards. Check `adaptations` in `scene.json` for the selected site.

## 10 Brady Johnston

Open **Brady Johnston** for designs that depend on the deposited atoms, residue neighborhoods or multiple models. Import the example first. Choose **Preset camera** for a direct comparison with the illustrated guide.

| Preset | Input | What to look for | Recipe ID |
|---|---|---|---|
| Side-chain neighborhood | 1MBO | Side-chain heavy atoms near the selected ligand or a fallback reference. | `bj_neighborhood_v1` |
| Deposited conformers | 1D3Z | One reference cartoon and extra Cα traces from other deposited models. | `bj_ensemble_v1` |
| Schematic lipid bilayer | 1ORC | A two-leaflet patch below the protein, with two tails per lipid. | `bj_bilayer_v1` |
| DNA base rails | 1LMB | Sugar traces and colored base plates in a protein–DNA complex. | `bj_dna_v1` |

### Verify the feature you requested

Use **Run output → scene.json → checks → project** to read the project-specific measurements.

- **Molecular Nodes** includes the neighborhood and conformer studies. At the default **4.5 Å** radius, 1MBO selects **20 residues**. Adjust `represent.detail_radius` to change the region. On 1D3Z, model 1 is the reference and models 2–5 contribute 76 Cα positions each. `represent.alternate_models` limits the extra traces.
- **Blender for Biochemists** includes the bilayer and DNA studies. The bilayer is illustrative. It does not infer a membrane pose. 1LMB gives 40 base plates. A protein-only input can retain the protein but has no DNA plates to draw.

> **A single cartoon can be correct.** Check the number of models in the input before increasing the conformer limit. Studio uses the deposited coordinate frame. It cannot recover missing models or bases.

## 11 Check a ligand or site

### Locate the selected ligand

1. Import `1MBO` as PDB with `data.chain` set to `"*"`. Choose **Basic modeling → Ligand elements**.
2. Render a preview. Open **Run output → scene.json** and read `adaptations`. For this file the automatic selection is **HEM A 155**, identified by atom serial **1234**.
3. To isolate a particular copy, open **Edit recipe JSON**. Inside `represent` replace the two corresponding values, adding `ligand_atom` if absent. Keep every other field.

```json
"ligand": "HEM",
"ligand_atom": 1234
```

Choose **Apply recipe** and preview again. The serial identifies the residue instance containing that atom. Atom 1234 and residue 155 are different identifiers. Select the card again to restore its defaults before trying another file.

![A myoglobin ligand displayed with element-colored atoms](../../src/molviz/evaluation/golden/pocket_cpk_v1.png)

### Try a protein without a ligand

Import `1ORC`, choose **Luminous Lab → Active-site macro**, then select **Preset camera**. Render a preview. Studio keeps the visual treatment. For the bundled file, the log identifies **LEU 7 on chain A**, Cα serial **37**, as the protein reference.

The automatic `"*"` selector ranks non-water HETATM residues with at least two heavy atoms. The largest heavy-atom count wins. A tie goes to the lowest heavy-atom serial. Check the chain filter when an expected ligand is missing.

> **Report the fallback accurately.** A central Cα is a framing reference. It cannot establish a binding site. Missing ligands can suppress distance guides. The ball-and-stick view uses deposited connectivity and a single bond width.

## 12 Render a density map

### Start with the included map

1. From a coordinate scene, choose **Browse all → Density contour**. The bundled file is `myoglobin_model.mrc`. To reload it explicitly, choose **Import structure**, enter that filename and select **Density map**.
2. The viewport displays **Density map · use the preset camera to render.** This is the expected map view. Choose **Render preview** to see the surface.
3. Open `scene.json` and find `density`. The example records `shape_zyx` of `[27, 28, 31]`, a voxel size of **2 Å** along each axis, **isovalue 0.65** and **stride 1**.
4. Try **Style lab → Layers**. Set **Isovalue** to `1.0`, keep **Grid stride** at `1`, then choose **Apply to scene → Render preview**. Compare the two jobs. A higher level generally encloses a smaller part of the field. The map itself stays unchanged.

![Illustrative contour from the bundled myoglobin map](../../src/molviz/evaluation/golden/density_model_v1.png)

### Bring your own density

Open a local uncompressed MRC or CCP4 map, or enter a valid `EMD-` accession with 4–8 digits. Use **Density map**. Map contents are checked during rendering. Use a threshold meaningful for that map and strictly inside its sampled value range. For the bundled map at stride 1, `density.range` runs from 0 to about 2.84.

If the sampled grid is too large, increase **Grid stride** from 1 to 2 and retry. The sampled grid must have at least two points per axis and at most 256³ points in total. The grid must be orthogonal with positive voxel spacing. Recheck fine features after subsampling.

> **Keep the data source clear.** The bundled map was calculated from Cα positions. It illustrates a contour and has no experimental density claim. A standalone map uses the recipe camera, materials and lights. Coordinate layers need a PDB or mmCIF input.

## 13 Recreate the PDF cover

The [PDF cover](USER_GUIDE.pdf#page=1) uses a transparent render of **1MBO**. This exercise changes its palette, sample count, color transform and image dimensions using the built-in JSON editor.

1. Import `1MBO` as PDB. Select **Basic modeling → Ligand elements** and choose **Preset camera**. Start from a fresh preset to keep its lens, lights and viewing direction.
2. Click the code icon **Edit recipe JSON**. Choose **Export JSON** to keep a copy before editing. The two snippets below are replacements inside the existing recipe. Keep the surrounding keys, braces and commas.
3. Inside `represent`, set `"ligand"` to `"HEM"`. Replace the value of `color` with this object.

```json
{
  "scheme": "sequence",
  "palette": ["#5636D5", "#4346DC", "#366FE2", "#198AB6", "#119891"]
}
```

4. Replace the value of the top-level `render` field with the following object.

```json
{
  "engine": "cycles",
  "samples": 32,
  "resolution": [1800, 1500],
  "view_transform": "Standard",
  "transparent": true
}
```

5. Choose **Export JSON**, save a new file such as `cover.json`, then click **Apply recipe**. Confirm **Preset camera** and the custom **1800 × 1500** output.
6. Choose **Render preview**. Expect a **432 × 360** proof. Check the violet-to-teal backbone and the element-colored heme. Choose **Render figure**. Open `render.png` on a light background to inspect its transparent edge.

> **Recover from an edit.** Use **Open JSON** to load the saved copy, then **Apply recipe**. Exporting writes a file. Applying updates the scene. If a field contains `value`, `min` and `max`, edit only `value` within those bounds.

## 14 Start from a reference image

Use one structure to set the appearance of another. You will keep the coordinates of **1MBO**, add a twisted ribbon segment and compare the result with **1LZH**. This exercise runs locally.

### Make a reference with Studio

1. Import `1LZH` as **PDB**. Choose **Basic modeling → Chain assembly** and **Preset camera**. Set **Cycles** to **12** samples. Click **Render preview**.
2. Check that you see both the orange and blue chains. Choose **Run output → Open folder** and copy `output/preview.png` to a convenient location such as `chains/preview.png`.

![The two chain colors to look for in the 1LZH reference](../../src/molviz/evaluation/golden/figure_chains_v1.png)

### Use it on a different structure

3. Import `1MBO` as **PDB**. Choose **Protein portrait**. Open **Inspector → Style lab → Create**. Select **New composition** to build from the coordinates. **Current scene** is useful when you want to keep an existing representation and camera.
4. In **Creative brief** enter `Teal ribbon with a triangular sweep on chain A residues 6-28`.
5. Click **Choose reference image** and select the copy. Alternatively, expand **Use a file path**, paste its full path and click **Analyze**. Set **Strength** to **80%**. Leave **Use planner** off if shown.
6. Click **Generate draft**. Wait for **Draft ready**. Stay in Style lab for [15](#15-build-and-select-layers). Regenerate if you change the brief, reference or strength.

> Use a single-frame PNG, JPEG or WebP up to 24 MiB and 32 megapixels. Studio estimates colors, tone and lighting. Dark backgrounds are lightened. A reference cannot recover a 3D structure or an exact camera.

## 15 Build and select layers

Continue with the **1MBO** draft from [14](#14-start-from-a-reference-image). Keep the whole protein visible while you highlight residues 6 through 28 on chain A.

### Twist one segment

1. Open **Layers**. Select the **Custom profile sweep** named `profile_1`. Confirm **Selection → Protein atoms**, **Chain** `A`, **From residue** `6` and **Through residue** `28`. Both endpoints count.
2. Keep the generated triangle. Scroll down in the right pane and set **Twist** to **125°**. Keep **Width** at 3.4 Å, **Thickness** at 1.1 Å, **Start scale** at 1 and **End scale** at 0.35.
3. To experiment later, pick a vertex and adjust its X and Y. Keep the polygon convex with the origin inside. A polygon button replaces the current section. **Undo** restores the previous edit.

### Add a translucent envelope

4. At the top of **Layers**, choose **Gaussian envelope** under **New layer type**, then **Add layer**. Use **Protein atoms** with the chain and both residue limits empty. Keep **Grid spacing** at 1.4 Å, **Gaussian σ** at 1.33 Å and **Iso level** at 0.8.
5. Rotate the guide to check the segment. Leave the editor open for [16](#16-edit-material-connections). The envelope illustrates the selected atoms. Use [12](#12-render-a-density-map) for a measured grid.

> A design can add six layers. Other choices include **Atom spheres**, **Backbone tube**, **Ribbon segment** and **Distance guides**. Narrow the selection or increase grid spacing if the mesh is too large. A gap in a backbone path can split a sweep.

## 16 Edit material connections

A material graph connects operations that set color, texture and surface finish. The target tells Studio which part of the scene uses the graph. Two targets can share a material.

### Connect a texture to the color mix

1. In **Materials**, set **Apply to → Main structure**. Keep the reference finish generated in [14](#14-start-from-a-reference-image). Check that **Source colors** shows the ribbon palette.
2. Click **+ Noise** once, then **+ Ramp** once. Scroll past the shader controls to the **Mix** card with the ID `mix_2`. The small ID distinguishes the two mixes.
3. Open **Input links** on that card. Set **Factor** to `noise_1`. Check that the incoming links include `mix_1` and `ramp_1`. Noise now controls how much of the ramp appears at each point.
4. Keep the current finish for [17](#17-light-and-compare-the-result). If you have different IDs, check the target and the order of the two additions. **Undo** reverses one edit. **Reset** restores the entire opening design and view.

### Change one part independently

Choose a layer under **Apply to** and use **New material** before editing a shared graph. Increase **Roughness** to soften reflections, decrease **Opacity** to reveal the protein or use **Coat** to add a glossy surface. Check the actual effect in a Blender preview.

> Studio offers compatible links and removes nodes that no longer feed the output. **Clear unused** removes unassigned materials. The limits are 12 material graphs and 18 nodes per graph.

## 17 Light and compare the result

Finish the composition from [16](#16-edit-material-connections). Use the same framing to judge changes in the surface and the light.

### Save the design and render it

1. Open **Lighting**. Set **Key rotation** to **24°**. Keep the other values for the first preview. **Top** and **Bottom** set the backdrop gradient. A transparent PNG hides it.
2. Click **Save JSON** and save a copy as `myoglobin-style.json`. Choose **Apply to scene**. Check that the Inspector says **Custom composition**. Click **Render preview**.
3. In **Figure**, open **Compare style**. Inspect the reference and preview together. Compare the color swatches and the separation of the highlighted segment from the rest of the molecule.

### Read the comparison

Lower appearance distance means a closer visual match. The calculation weights foreground colors at 55%, background at 20%, contrast at 15% and highlights at 10%. Coverage helps explain framing differences. Check the molecular selection separately.

4. Open `output/scene.json` in the job folder. Under `checks.layers`, the bundled exercise gives **23 anchors** for `profile_1` and **1,217 atoms** for `envelope_1`. Check `checks.materials` for the assignments.
5. If the shadows obscure a fold, raise the fill slightly. If the edges disappear, adjust the rim. Preview again after each change. When satisfied, choose **Render figure**.

> Keep the reference file. A v2 recipe saves measurements, strength and a hash. Reopening it can show the measurements even when the original pixels are unavailable.

## 18 Plan a figure locally

**Tools → Brief planner** accepts English and Chinese. Use a short request that names the subject and the visual cue. For an offline exercise, set **Model services → Planner → Local rules** and **Image critic → Manual review**. Save settings. Preset search uses saved roles automatically.

### Find an existing look

1. Choose **Planning mode → Search presets**. In **Figure brief** type `Show the ligand in 1MBO with element colors`.
2. Set **Structure or accession** to `1MBO` and **Source format** to **PDB**. If that structure is open, you can click **Use 1MBO.pdb**.
3. Set **Maximum rounds** to **1** and click **Run planner**. Open `output/run-…/run.json`. The local example selects `pocket_cpk_v1`. Look in `final/` for `render.png` and `recipe.json`.

### Make a new design from a reference

4. Switch to **Free composition · reference image**. Clear the brief, keep `1MBO` and choose the reference from [14](#14-start-from-a-reference-image). Set **Strength** to **80%** and **Maximum rounds** to **2**. If offered, leave **Use configured models for planning or preview review** off.
5. Click **Run planner**. Compare the `round-1` preview with `final/render.png`. Check `events.jsonl` for decisions and `run.json` for `best_round` and `reference_distance`.

> The round limit is 1–3. A run can finish early. Local reference matching favors the closest valid preview. Without a critic, `"score": null` means the image awaits visual review.

## 19 Connect model services

Model services are optional. **Planner** proposes a design. **Image critic** reviews rendered previews and needs a model that accepts images. You can enable either role on its own.

### Set up one role

1. Open **Workspace settings → Model services**. Select **OpenAI-compatible** for a compatible local server, or select **OpenAI**, **Anthropic**, **Gemini** or **DeepSeek** for the matching service.
2. Choose or type the **Endpoint**. Use the API base URL. Start your server first. Studio suggests `http://127.0.0.1:11434/v1` for Ollama, port `1234` for LM Studio and `8000` for vLLM.
3. Verify the destination before entering the **API key**. Leave it blank for an unauthenticated local server. Open **Model ID** with the arrow or **↓**. Choose **Refresh model list** or type a known ID if listing is unavailable.
4. Pin an ID for repeatability. **Follow newest dated model** is available when the provider returns creation dates. **Vision unreported** means image support is unknown. Click **Save settings**. Run a one-round test on `1MBO` and check `models` in `run.json`.

### Decide what to share

In Style lab, **Use planner** shares the brief, design, selection summary and appearance measurements. Sending a reference thumbnail requires a separate choice. Its longest side is at most 768 pixels. Labels remain visible. In free composition, enabling configured models can send rendered previews to the critic.

> Keys are stored in plain text in the user's settings, normally `~/.config/MOLVIZ/workbench.json` with permission `0600`. Keep it private. Replace a key or click **Remove** and save. Changing the provider or endpoint clears that role's saved key.

## 20 Extract a method from notes

**Method mining** applies recognized instructions from a local text file to a template. The URL identifies the source. Studio reads the supplied notes and does not download or transcribe a video.

### Reproduce the supplied method

1. Open **Tools → Method mining**. Keep the example **Method note** named [IMPORT_METHOD.md](../../src/molviz/resources/templates/IMPORT_METHOD.md) and the supplied [Molecular Nodes import tutorial](https://bradyajohnston.github.io/MolecularNodes/tutorials/importing.html) in **Tutorial source URL**.
2. Set **Template recipe ID or file** to `hero_v1`. Use `1MBO` under **Structure or accession** or leave it empty to use the template input. Click **Run mining**.
3. In `output/candidate-…/` open `method.json`. Under `steps`, lines 7 and 9 switch from cartoon to ribbon. Lines 17 and 18 set a 65 mm lens and 0.8 framing.
4. Compare `preview.png` with `recipe.json` and inspect `scene.blend` if needed. The status `awaiting human review` means the candidate still needs checking. Keep the JSON if it works. The preset library stays unchanged.

### Write a short method note

For your own reproduction of a registered source, save a local `.md` or `.txt` file. Use a supported style instruction and one assignment per line. For example, try these lines in a copy.

```text
Choose ribbon
camera.lens = 65
camera.framing = 0.8
render.samples = 12
```

Studio accepts registered tutorial video links and the author's Molecular Nodes tutorial pages. Check the recorded line numbers and the note hash before reusing a candidate. Omitted instructions may be outside the supported vocabulary.

## 21 Run an evaluation

Use **Evaluation** to check the installation, compare changes or collect images for review. A completed suite tells you about its test inputs. Check your own figure separately.

| Evaluation suite | What the report tells you |
|---|---|
| Recipe regression | Rebuilds 19 presets, reopens the scenes and checks each result. |
| Composition regression | Tests six v2 cases including a missing ligand, mmCIF, a grid and Blender replay. |
| First-pass review | Renders assigned briefs once and retains images for rating. |
| Bilingual retrieval | Checks which recipes local rules select for 58 English and Chinese briefs. Compares `matched` and `compiled` with `cases`. |

### Collect and rate first attempts

1. Choose **First-pass review**. Leave **Assignments**, **Primary scorecards** and **Human scorecards** empty for the six bundled assignments. Click **Run evaluation**.
2. Open `output/report.json`. Match each case ID to its folder in `output/report-images/`. Check `passed` and the preview before scoring.
3. To record ratings, follow the [rubric](../../src/molviz/evaluation/RUBRIC.md) and the [scorecard format](../../src/molviz/evaluation/first_pass_reviews.json). Supply one entry per assignment. For each successful render, use the exact `image_key` from this run. Rate the current image afresh.
4. Select the completed file in **Primary scorecards** and rerun the same assignments. Add **Human scorecards** only alongside primary ratings for a paired comparison. A usable result passes the hard checks and scores at least **4.0 / 5**.

> Studio runs one job at a time. **Cancel job** stops the active work. On **Failed**, read **Console log** and inspect any report that was written. A cancelled run may have only partial evidence.

## 22 Find and restore a job

Choose **Library** and filter by name, workflow or status. Select a job and check its date. Click a PNG to inspect it, a JSON file to read it or **Open folder** to reveal the job directory. If history looks empty, verify **Workspace directory** in the gear menu.

### Read a render folder

| Location relative to the job | What to keep |
|---|---|
| `job.json` and `console.log` | Request, status, timing and messages |
| `recipe.json` | Submitted render settings, including the interactive pose when used |
| `output/preview.png` | Small proof available in both kinds of render job |
| `output/render.png` | Full figure from **Render figure** |
| `output/scene.blend` | Editable scene for the rendered size |
| `output/scene.json` | Effective settings, selected atoms, checks, camera and device |
| `output/provenance.json` | Input hash, attribution and Blender build |
| `output/recipe.json` and `output/design.py` | Extra v2 files for the authored design and Blender replay |

### Restore or reuse a recipe

- To **restore a preset render**, import the original file. Choose **Edit recipe JSON → Open JSON** and open the job's root `recipe.json`. Choose **Apply recipe** and **Preset camera** to use the saved camera. The reduced settings in a preview's `scene.json` describe that preview.
- To **restore a composition**, select the output `recipe.json` and click **Use recipe in studio**. Studio checks the original input. If the file moved, import the same copy first and use **Apply style to current input**.
- To **change the subject**, import a compatible file, reopen the job and apply the style to the current input. Check chain IDs, residue ranges, ligand, camera and aspect ratio again.

## 23 Continue in Blender

Open the final job when you want to work at full resolution. A scene from **Render preview** uses preview dimensions.

### Edit a copy

1. In **Library**, select the job and click `scene.blend` in the file list to launch Blender. Alternatively, use **Open folder** and open the file from `output/` with Blender 5.3.
2. Choose **File → Save As** and save a copy in a new folder. Check the output path and image size. The generated scene uses a relative path such as `//render.png` or `//preview.png`. Keep new work separate from the original files.
3. Use the camera view to inspect the crop. Make a small lighting adjustment, render a still and save it under a new name. Changes in Blender stay in that file.

### Replay a Style lab design

4. For a v2 scene, open **Scripting**. In the Text Editor select the embedded `design.py`. Review the program. Automatic execution is disabled. Only run scripts you trust.
5. In the copy from [17](#17-light-and-compare-the-result), look for `twist` in `LAYERS`. Try changing `125` to `45` degrees. Choose **Run Script**. Inspect the highlighted segment and render the result.
6. Compare with the original. The script rebuilds optional layers, bound materials and lights from stored anchors. It keeps the base structure and camera.

> The program checks the scene identity and anchors. Use the matching scene and program together. For different atoms or a reproducible change, edit the recipe in Studio and render a fresh job. A manual Blender edit leaves the earlier JSON records unchanged.

## 24 Repeat from the terminal

This optional exercise uses the full AppImage and bundled structures. Place the executable in an empty directory and open a terminal there. These commands build the draft from [14](#14-start-from-a-reference-image) before the manual edits in [15](#15-build-and-select-layers)–[17](#17-light-and-compare-the-result).

### Make a reference and a draft

```bash
studio=./MOLVIZ-Studio-1.3.1-linux-x86_64.AppImage
"$studio" --runtime-info

"$studio" --cli render --recipe figure_chains_v1 \
  --pdb 1LZH --preview --out chains

"$studio" --cli compose --pdb 1MBO \
  --brief "Teal ribbon with a triangular sweep on chain A residues 6-28" \
  --reference chains/preview.png --strength 0.8 --out draft.json
```

### Preview and export

```bash
"$studio" --cli render --recipe draft.json \
  --pdb 1MBO --preview --out proof

"$studio" --cli render --recipe proof/recipe.json \
  --pdb 1MBO --out final
```

Inspect `proof/preview.png`, then `final/render.png` and `final/scene.blend`. The v2 `proof/recipe.json` retains the intended full resolution. For the edited version, replace `draft.json` with your saved `myoglobin-style.json` and choose new output folders in both commands.

- For local coordinates, pass a quoted file path to `--pdb`. For an mmCIF accession use `--pdb 1AKI --source mmcif`.
- Add `--device cuda` to a Cycles render to require CUDA, or `--device cpu` to test CPU rendering. See the [CLI reference](CLI.md) for additional workflows.

> Use separate preview and final directories. A preview written to a previously managed full-render directory can remove the earlier `render.png`.

## 25 Fix common problems

Start with the affected job's **Console log**. Keep its folder while you test. Change one setting at a time, then try the small proof in [03](#03-render-your-first-figure).

| Symptom | What to try |
|---|---|
| The AppImage will not launch | Allow execution. Check a graphical Linux session or WSLg, free temporary space and `--runtime-info`. Start it from a terminal to see any error. |
| Lite cannot find Blender | Set **Blender executable** to an executable file for Blender 5.3. The CLI uses its own default search. Set `MOLVIZ_BLENDER` to the full executable path for a CLI override. |
| A structure fails to load | Test `1MBO` as PDB. Check file path, source format, chain, model and alternate location. An uncached ID needs a connection. Reimport a changed file. |
| The view and PNG differ | Check the job date, **Interactive 3D view**, the output aspect ratio and **Fit**. Render a new preview. For a preset close-up, select **Preset camera** after moving the view. |
| OptiX fails or the GPU seems idle | On WSL try `nvidia-smi`, then **Cycles → CUDA**. Read `backend` and `devices` in `scene.json`. Test **CPU** to isolate a device problem. The live viewport and Blender can use different backends. See [07](#07-choose-quality-and-device). |
| A ligand, trace or layer is missing | Read `adaptations` and `checks`. Confirm the input contains the required atoms and the selected chain or models. See [11](#11-check-a-ligand-or-site). |
| A map fails or a mesh exceeds its limit | Check the sampled range and stride in [12](#12-render-a-density-map). For an envelope, narrow the selection or increase **Grid spacing**. |
| **Apply to scene** is disabled | Click **Generate draft** after a change to the brief or reference. Check the status below the editor. |
| No models appear | Verify the base URL, service and key. Refresh, or enter a supported ID manually. Use **Local rules** and **Manual review** to continue offline. |
| A full image appears small or missing | Check that the job was **Render figure** and open `render.png`. Preview jobs contain only the smaller PNG. |

> When reporting an issue, include the version, edition, preset, input format and relevant error lines. Remove secrets, private file paths and unpublished data from anything you share.

## 26 Check and archive a figure

Before you send a figure to a collaborator, make one final check at its intended size. Keep enough information to rebuild the same view later.

### Check the scientific content

- Confirm the accession or exact local file, model, chains, alternate location and residue numbers. Check `adaptations` and any notes in `checks.layers`.
- Identify what each color encodes. A central protein reference, illustrative envelope or schematic bilayer needs a clear caption. For a map, record the source, threshold and stride.
- Open `render.png` at **1:1** and at publication size. Inspect labels, cut surfaces, silhouettes, missing atoms and unexpected clipping. Check transparency on the page color.

### Save a reproducible set

1. Keep the original coordinates or map, any reference image, the final job folder and the caption together. Add the matching preview job if you need to explain an edit.
2. Record the Studio release, Blender build, recipe ID, camera choice, final dimensions and device. For a planned figure, keep `run.json` and the selected round. Record any manual Blender changes.
3. Reopen the recipe with the original input and make a new preview. Compare framing and selections. Keep the full-resolution PNG alongside the editable scene.
4. Before sharing, check attribution, input and reference permissions, private paths and logs. Keep the settings file out of the archive.

## 27 Match a reference locally

Use **AI Studio → Quick** for a first pass from an image. The entire exercise runs locally, without a model, an API key or a preset selection. You can use a reference made in chapter [14](#14-start-from-a-reference-image) or a still PNG, JPEG or WebP of your own.

1. Import `1MBO`, select **1280 × 720** and **8 samples**, and choose **Automatic** for the device. Click **Choose reference image**.
2. Open **Scene · All channels**. For a clean example, include the whole subject and some background. A picture with several panels works better with one panel selected. Keep **Colors**, **Finish**, **Lighting** and **Background** and choose **Apply reference**.
3. Select **Ribbons & bases** for an open illustration of the backbone or **Surface** for a solid shape. Try **Illustrated edges** for a flatter finish. For a fixed shot, orbit in **3D view** and check **Lock 3D camera**. For automatic framing, leave it unlocked and include **Framing**.
4. Leave **Review before export** on. Click **Create local preview**. The first result appears as `v01`. Read the **Preview report** and look at the silhouette. A good match on one measurement can still hide an important part.
5. Choose **Edit color** and click a visible surface. Check the selected part, choose a color and click **Create edited preview**. Review the new project in **Library**. The previous scene is still available.
6. Click **Detail** near an edge to inspect that area at the requested size. Export the version you want. Save the PNG and the `.blend` file. Use `program.py` to inspect how Studio built the scene.

![Quick study with an imported structure and reference](../images/ai-quick.png)

**Try two samples.** Load `1LZH` and confirm both chains are selected. Sample one color with **Colors** and **Apply to → A**. Reopen it, sample a second color and select chain B. Choose **Add as sample**. Use **Surface** for both. A smoothed envelope built from Cα positions is illustrative. It supplies no missing atoms or experimental density. See [Sample an image](AI_STUDIO.md#sample-an-image).

## 28 Review a model or agent design

Choose this workflow when a figure needs custom modeling, instructions in words or several rounds of visual review. A connected service can process shared data and charge for its work. Check the sharing switches before starting.

### Work with a configured model

1. In **Workspace settings → Model services**, configure a planner for Blender Python and, for image review, an image-capable critic. See [19](#19-connect-model-services). Open **AI Studio → Model**.
2. Import a structure, attach the image and frame the subject. Keep the camera locked to preserve the pose. Ask for a specific change. Try “Keep the full chain in view. Use a smooth teal surface, soft side lighting and a pale background.”
3. Enable reference thumbnail sharing only if the planner should see the pixels. To use a critic, allow preview sharing. Set **Rounds** to 3 and allow enough requests for planning, critique and any repairs. Leave **Review before export** on.
4. Start the design. Studio can stop before the last round. Check each available version in **Compare** and read the critic’s notes. Inspect relevant features yourself before exporting. A critic rating expresses a visual preference.

### Work with Codex

1. Choose **AI Studio → MCP**. Confirm the view, references and brief. Set **Share reference thumbnails** and **Share render previews** separately. For three agent reviews, share previews and allow enough attempts. With previews kept local, review them yourself.
2. Keep **Review before export** on. Click **Prepare project**. Use **Start Codex** with a signed-in local CLI, or **Copy instructions** for a connected session. A client that lists only six tools needs a fresh session to see all 13.
3. Inspect the previews. **Export v01** approves and renders that exact version. Choose a different version if preferred. Revoke the handoff when work is finished. The local project remains available.

See [AI Studio](AI_STUDIO.md) for request limits and recovery. The [MCP guide](MCP.md) explains connection options, local approvals and the data sent to an agent.

## 29 Render a series

Use **Tools → Batch studies** to compare several local structures with one appearance. Each project gets its own camera fit and saved input. A batch uses the first model and all chains.

1. Pick two local files with different shapes. Choose **Add files** or **Add current structure**. You can queue up to 64 distinct files.
2. Attach one reference for the whole scene. For common colors and finish, keep **Colors** and **Finish**. Leave **Framing** off when the subjects need different margins.
3. Choose output size, sample count and device. Keep **Review previews before export** on and click **Create previews**. Let the jobs run in order. A failed item has its own message and later items can continue.
4. Open both completed cards. Compare the colors, framing, ligand visibility and scale. Check the **Preview report** and adjust each study as needed. Export only the approved versions.

![Reviewing completed projects in Batch studies](../images/batch.png)

**If a file changes**, remove it and select the current copy again. **Cancel batch** stops unfinished items. Already completed projects stay in **Library**. When specific chain choices or different contour levels are necessary, prepare separate studies.

> An independent camera fit makes differently sized objects easier to see. It does not preserve a common physical scale across the series. Use a calibrated scale before comparing sizes.

### Further reading

- [Desktop controls](DESKTOP.md) and [Style lab reference](COMPOSITION.md) explain the workspaces and supported editing operations.
- [Command line](CLI.md) and [Performance](../development/PERFORMANCE.md) cover automation and runtime choices.
- [Design](../architecture/DESIGN.md), [input sources](../../src/molviz/resources/structures/SOURCES.md) and the [review rubric](../../src/molviz/evaluation/RUBRIC.md) explain the compiler, bundled data and rating criteria.
