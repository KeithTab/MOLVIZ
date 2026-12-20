# AI Studio design handbook

## Quick study

Quick constructs a Blender Python program locally from the selected structure, the appearance of any samples and your controls. It works without a model. Use the [illustrated walkthrough](USER_GUIDE.md) for an introduction to the interface.

### Choose the subject before choosing the look

| Input | A useful first choice | Inspect in the preview |
| --- | --- | --- |
| Folded protein | **Ribbons & bases** | Do the termini and secondary structures remain distinct? |
| Protein–nucleic acid assembly | **Ribbons & bases**, then a broadside view | Are the strands visible without masking the protein? |
| Dense multi-chain structure | **Surface** with a separate color for each chain | Do local silhouettes merge at the interface? |
| A backbone with gaps | **Beaded trace** | Do the stops and isolated sites agree with the structure? |
| Protein interior | **Cutaway** | Does the open side face the chosen camera? |
| 3D MOL or SDF | **Ball & stick** or **Space filling** | Can you see each supplied bond you need to discuss? |
| MRC or MAP | Start with the contour, then style the surface | Does the chosen isovalue represent the data you intend to show? |

**Automatic** lets the local design react to the input. A reference can guide its choice of form. Explicit representation choices are useful when comparing the same subject under different lighting.

**Illustrated edges** emphasizes the silhouette. Line width depends on the view. **Reveal through surfaces** can create viewing windows for up to four prominent non-water hetero groups. Check their identities before describing them as ligands. A structure without such groups can still be rendered.

### Make an informative comparison

Keep the input, locked camera, aspect ratio, device and sample count fixed. Change one property and select **Rebuild local preview**. Use **Compare** at the same zoom. If the outline changes, verify the representation before changing the colors.

## Read the geometry

![Myoglobin cutaway, DNA trace with colored bases and a caffeine ball-and-stick model](../images/quick-modeling.png)

The three panels use [myoglobin 1MBO](https://www.rcsb.org/structure/1MBO), [DNA 1BNA](https://www.rcsb.org/structure/1BNA) and an [ideal caffeine conformer](https://www.rcsb.org/ligand/CFF). Each panel has its own scale.

### Protein and nucleic acid

- **Beaded trace** interpolates through the actual Cα or C4′ positions. Each chain segment gets its own tube. A bead marks an anchor. It does not represent every atom in the residue.
- **Cutaway** keeps the back of an approximate Gaussian envelope and draws the open edge. Rotate the guide and rebuild to move the section. The ribbon and source coordinates remain intact. **Reveal through surfaces** adds local transparency near existing groups.
- Base plates use complete ring coordinates and a schematic stem. Quick colors A gold, G red, C green, T blue and U slate. A matching **Colors** reference overrides that palette. No base pairing is inferred.

### Small molecules

A solid pair or trio of rods denotes an explicit double or triple bond. A solid and dashed pair denotes a supplied aromatic type. A single rod may also show connectivity without a specified order. Verify chemistry against the original file. Space filling uses approximate visual radii. See [MOL and SDF inputs](USER_GUIDE.md#model-a-small-molecule).

Studio reads a display subset of [V2000 and V3000](https://mdli.com/downloads/literature/ctfile.pdf). It accepts ordinary atom and bond tables with 3D coordinates. Query atoms, multi-center bonds and continued V3000 lines need conversion first. In the saved Blender file, inspect the hidden source mesh for `atom_id`, `formal_charge` and edge `bond_type` attributes where supplied.

## Direct the reference

Each sample can be a full image or a rectangle. The allowance is three samples in total, including repeated crops. Supported files are PNG, JPEG and WebP up to 24 MiB and 32 million pixels. Choose the channels for the part of the sample you want to retain.

| Channel | What it guides | Where it applies |
| --- | --- | --- |
| Colors | Dominant palette and small accents | Scene or chain |
| Finish | Surface appearance and highlight character | Scene or chain |
| Shape style | Representation cues | Scene or chain |
| Lighting | Direction and contrast | Scene |
| Background | Surrounding tone and variation | Scene |
| Depth | Relative focus and separation | Scene |
| Framing | Subject coverage and composition | Scene |

### Two chains, one reference

Load `1LZH` with both chains. Open a reference and sample its cooler area. Target chain A and keep **Colors** only. Add another sample of its warmer area for chain B. Use the third slot for the full image with **Lighting** and **Background**. This example contains sparse Cα coordinates. Inspect the illustrative surface or ribbon accordingly.

If a sample has a noisy border, a legend or a printed label, tighten the crop. Turn off Shape style and Framing when the foreground is hard to separate. An accent color can come from lettering. It has no automatic chemical meaning.

### Preserve the viewpoint

Set the output aspect ratio first. Choose **Views** or move the 3D guide to lock the perspective. A locked camera takes priority over reference framing. To allow automatic reframing, switch off **Lock 3D camera** and create a new preview. The guide approximates the scene, so a thick surface may need more margin.

## Use a model

Choose **Model** for a custom Blender scene or a targeted edit. In **Workspace settings → Model services**, configure **Planner**, choose a provider and enter the endpoint, model ID and any required key. Use the dropdown to see available IDs. Set **Image critic** separately if you want another service to review images.

![Example model controls with separate planner and review effort settings](../images/model.png)

*This screenshot uses test roles. Pick a model ID available to your own endpoint.*

Supply a reference, a written brief or both. With **Review before export** on, choose **Start design** or press **Ctrl + Enter** in the brief. The model writes Blender Python. The local worker validates the program, builds the scene and renders it. A useful first brief is specific about what must stay fixed.

> Keep my locked view. Use narrow blue ribbons and a warm highlight on existing non-water groups. Light from the upper left against an off-white background. Leave open space above the structure.

The language model can change geometry and materials within the permitted Blender operations. Inspect the result before using it in a figure.

## Choose reasoning effort

For a supported DeepSeek configuration, choose the saved default in **Workspace settings**. Use **Planner effort** in Design for one run. When you configure a separate supported critic and enable preview sharing, **Review effort** can be set independently.

| Control | API value | A starting use |
| --- | --- | --- |
| Off | `none` | Small, explicit edits |
| Low | `low` | A localized material or lighting change |
| High | `high` | A new scene with several constraints |
| Max | `max` | A difficult design with a larger time and token allowance |

Reasoning effort can affect latency and billed tokens. Choose **Samples** independently for Cycles noise and **Resolution** for image dimensions. Check which image types your particular model and endpoint accept.

### Budget a three-round review

1. Supply explicit model IDs and select a vision-capable critic. With **Use planner for reviews**, the planner must accept images.
2. Enable **Send previews for review**. Set **Rounds** to 3 and **API calls** to 6. Keep **Review before export** on if you want to make the final choice.
3. A straightforward run uses one design and one review request per round. Reviews emphasize composition, appearance and detail in sequence. The critic can return a score, comments and a stop decision.
4. Inspect the versions. The best score is selected automatically, with the earlier result winning ties. You can choose another version before export.

The round count is a ceiling. A lookup, repair or protocol fallback can consume part of the same call budget. Acceptance, a stalled revision, a time limit or repeated lower scores can end a run early. **Cancel job** stops further local work. A service may bill for requests it already received.

## What leaves the computer

With local files or bundled inputs, **Quick** needs no remote model. Fetching a previously unseen accession contacts the corresponding structure archive. Manually loading a provider's catalog can contact its endpoint independently of a design run.

| In Model | What the selected service can receive |
| --- | --- |
| Create or refine | Brief, structure statistics, target chain IDs, framing requirements and selected appearance measurements. Edits can include prior instructions, scene labels and program text. |
| Repair a rejected edit | Code or an excerpt, relevant lines and a diagnostic. |
| Send reference thumbnails | Reduced PNGs of selected regions with file metadata removed. Both design and review services can receive them. |
| Send previews for review | Rendered previews, the brief and measurements. Review feedback informs the next edit. |
| Send one detail crop | One native-scale region up to 512 × 512 in the last planned review, when the requested long side exceeds 768 pixels and time permits. |
| Review before export | A local decision to pause before the final render. It does not control image sharing. |

The request builder omits raw coordinate files, source paths and credential values from the design prompt. Text, identifiers, code and visible pixels can still contain sensitive information. Changing a sample resets thumbnail consent. Check both the planner and critic before enabling image sharing.

### External clients

In **MCP**, the client chooses its own model and handles billing. A prepared grant is limited to one project. **Share reference thumbnails** and **Share render previews** are separate permissions. Local approval applies to the selected version. Revocation blocks subsequent tool access to that project. Data already sent to a client cannot be recalled.

Exporting or copying a saved scene, local material edits and script reuse make no model requests. Do not publish the private workspace or the settings file.

## Work with an external client

Select **MCP** in Design. Load a source, set your view, enter a brief or attach a reference and choose **Prepare project**. For an existing scene, open the version first and use **Edit the selected scene** for a targeted revision.

![The MCP panel before a new project is prepared](../images/mcp.png)

1. Set **Review rounds**, **Preview attempts** and the time per task under Advanced settings. A failed build still uses an attempt. The client's own model request budget is separate.
2. With a connected client, choose **Copy instructions**. Where available, **Start Codex** starts a project-specific session. A remote client may still transmit the brief and tool results.
3. Let the client submit and check a preview. When image sharing is off, inspect the result on your own machine. Use **Export** to approve and render a selected version locally.
4. Choose **Revoke access** when finished. Completed versions remain in **Projects**.

Use the [MCP guide](MCP.md) for registration, the tool sequence, permission details and local approval commands.

## Review a preview

Preview renders use a longest side of at most 768 pixels and up to six samples. Use **Preview report** for evidence about the actual scene. The report depends on the source type and the geometry the program created.

![A locked camera with chain checks and measured appearance differences](../images/evidence.png)

- **Camera** identifies the recorded lock. A locked camera cannot prevent a script from moving the visible geometry. If the orientation appears wrong, compare the object's transforms with the source snapshot.
- **Check framing** flags sampled geometry beyond the locked frame. Open **Preview report** for the affected edges. Keep an intentional crop, zoom out in 3D or unlock the camera and rebuild.
- **Source proximity** samples distances near the selected structure using a 4 Å neighborhood. **Ribbon alignment** compares available ring centers to anchors within 2.5 Å. Check individual chains if a long segment appears absent.
- **Visual differences** report measured changes. Lower values mean closer measurements for a given property. Use your own judgment for readability and scientific meaning.

Inspect a detail at output scale before judging outlines or focus. The interactive guide, a low-sample preview and the final Cycles image serve different purposes. Geometry checks are useful for locating a mismatch. They cannot establish chemical identity, binding or biological significance.

## Reuse or recover a design

**Code** shows the saved Python and available rejection text. The program relies on the AI Studio runtime. Use Studio for execution. The editable Blender scene opens independently.

![The program saved with a selected version](../images/code.png)

- **New view** — open **3D view**, adjust the camera and lock it. For an exported project, choose **Version actions → Render selected version**. An active external grant keeps the framing it was given.
- **New input** — open a stored version, then import another structure. Choose **Reuse v01 on …** to rebuild with its program. Check assumptions about chain names and missing groups. **Open previous scene** returns to the source.
- **Custom edit** — switch to **Model**, describe just the change and select **Refine version**. This uses a model and keeps the original project.
- **Local retry** — if the first design saved an eligible rejected script, read it in Code. **Retry locally** revalidates it against the archived input in a separate job. Missing or incomplete code can require a fresh design.

## Inspect the project files

The desktop stores a job record and its output folder together. The CLI accepts the output folder directly. Preserve the full directory, including hidden files, when archiving or moving a project.

| Within `output/` | Contents |
| --- | --- |
| `session.json` | Input identity, settings, reference roles, events, budgets, versions and selection |
| `.coordinates.json` | Local structure or contour snapshot used for replay |
| `reference-1.png` and later samples | Reduced copies of selected image regions |
| `v01/` and later versions | Preview PNG, Blender scene, program, edit, scene details and logs where available |
| `final/` | `render.png`, `scene.blend`, `program.py`, `scene.json`, `provenance.json` and render log |
| `rejected-XX.txt` | Rejected script text when retained for diagnosis |

### Diagnose a camera mismatch

Read `settings.camera` in `session.json`. A null value means no camera was requested. On a locked run, compare `camera_locked` and `camera_pose` with `camera_matrix` in the relevant `scene.json`. Inspect the subject transforms and aspect ratio as well. The 3D guide uses a lightweight representation.

### Keep a reproducible record

Keep the selected source file, its model and chain selection, references you have permission to retain and the final provenance record. A change to the map level, stride or coordinate selection changes the subject. Document estimated secondary structure and illustrative surfaces in the figure description.

Studio validates the program and runs construction and rendering in separate Linux processes with restricted access. A render opens the scene with automatic script execution disabled. Review the contents of externally supplied Blender files before enabling scripts in Blender.

## Blender Python helpers

These bindings are available to the design program. Use them to reference existing coordinates consistently across inputs. The scene also provides `scene`, `world`, `camera` and `radius`.

| Binding | Use |
| --- | --- |
| `atoms`, `ligands`, `waters` | Atoms exclude water by default. Non-water hetero groups can include ions. Inspect their residue names. |
| `chain_ids`, `traces`, `secondary`, `modified_atoms` | Polymer keys, backbone segments, annotations and modified polymer atoms. Respect trace breaks. |
| `bonds`, `bond_pairs` | Explicit atom ID pairs and matching position pairs. |
| `bond_orders`, `formal_charges` | If present, aligned with bonds and atoms respectively. Types 1–4 mean single, double, triple and aromatic. Zero is unspecified. |
| `add_spheres`, `add_bonds` | Batch common geometry into a mesh. Handle empty groups. |
| `add_ribbon`, `add_bases` | Set `trace=True` on a ribbon for a tube. Supply `materials` keyed by base on the plate helper. |
| `add_surface`, `add_section` | Draw a full or sectioned envelope. The latter takes a name, centers, material and optional edge material. |
| `density`, `add_contour` | Use the selected MRC or MAP contour. |
| `add_atom_model` | Draw selected atoms and recorded bonds, including connected `ATOM` records without a usable polymer trace. |
| `add_ligand`, `reveal_hetero` | Use `display="sticks"` or `"filled"` with optional element `materials`. Use the second helper for surface windows. |
| `studio_material`, `linear_color` | Create a material or convert display colors into linear values. |
| `studio_lighting`, `studio_background` | Place camera-relative lighting and set an independent backdrop. |
| `scene_parts`, `recolor_parts` | Inspect or update tagged geometry by kind and optional source chain. |
| `frame_view`, `frame_geometry` | Choose a supported viewpoint or fit the displayed geometry. |
| `frame_subject`, `frame_broadside` | Fit along the current axis or use a principal-axis view. Camera locks take precedence. |

For repeatable command-line examples, see [CLI](CLI.md). For the construction, isolation and storage boundaries, see [Architecture](../architecture/DESIGN.md).
