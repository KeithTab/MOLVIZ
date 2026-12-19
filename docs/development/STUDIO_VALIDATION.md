# AI Studio validation · 1.3.1

**The test question.** Can a user carry a reference look to a different structure, keep a deliberate camera choice and review the result before export? This report separates software invariants, approximate geometry checks and visual observations. A completed render can still be a poor illustration.

## Reproduce the offline matrix

Use a Linux checkout with the MOLVIZ Python environment, a working Blender 5.3 and process isolation. From the project root, choose a fresh output directory. These commands need no account and make no model requests.

```bash
module add Miniforge3/25.3.0-3
conda activate "$PWD/.conda/molviz"
export PYTHONPATH="$PWD/src"
runs=$(mktemp -d)
python -m molviz.evaluation.studio_matrix --out "$runs/bundled"
python -m json.tool "$runs/bundled/matrix.json"
```

The runner crosses five bundled files with three bundled illustrations. It rotates 576 × 360, 464 × 464 and 360 × 576 across both axes. These are three-sample Cycles previews for diagnosis. Keep higher sample counts for publication. Each folder retains the source snapshot, sanitized reference, program, preview, scene and report. The runner writes a partial summary after each case and returns a failure status for failed cases. Reuse neither an existing job folder nor an existing matrix folder.

For a different collection, pass local files explicitly. The two lists form a Cartesian product. Supply an image that you are allowed to use. A directory with the six files below and a busy, softly focused illustration is sufficient for a comparable run. The private image used during development is excluded from the application and source bundle.

```bash
data=/path/to/structures
art=/path/to/reference.jpg
python -m molviz.evaluation.studio_matrix --out "$runs/other" \
    --input "$data"/{1A3N.pdb,1BRS.cif,1D66.cif,1FAT.cif,1GFL.cif,1UBQ.pdb} \
    --reference src/molviz/evaluation/golden/{hero_v1,figure_vdw_v1}.png "$art"
```

The second collection covers [1A3N](https://www.rcsb.org/structure/1A3N), [1BRS](https://www.rcsb.org/structure/1BRS), [1D66](https://www.rcsb.org/structure/1D66), [1FAT](https://www.rcsb.org/structure/1FAT), [1GFL](https://www.rcsb.org/structure/1GFL) and [1UBQ](https://www.rcsb.org/structure/1UBQ). It includes assemblies, protein with DNA, modified residues and a small single-chain example. These were separate from the initial development set. Later experiments reused some of them to investigate specific failure modes. They are regression cases. An unseen collection from another lab remains valuable.

## Reading matrix.json

- Each trial must produce a single local version with zero model requests and no full export. Studio checks the saved source digest, requested size, evaluated mesh, component inventory and source report. The program checks recorded ribbon centers when the mesh layout allows it.
- **Proximity** measures the fraction of sampled source sites within 4 Å of a sampled vertex or a confirmed point on an evaluated face. Studio chooses anchors per chain and atom positions on untraced chains. Hetero-only and contour inputs have separate fallbacks. When all polymer parts have compatible tags the check is chain-specific. Shared or untagged geometry uses a scene-wide estimate, which can count neighboring chains. Neither check proves identity or visibility.
- **Trace samples** count ring centers at source positions on helper ribbons. Each tested center should be within 2.5 Å of the corresponding anchor after smoothing, transforms and compatible modifiers. Atom, surface and density studies can legitimately have zero trace samples.
- **Fill** measures the absolute change in the longer normalized foreground span. **Palette** averages nearest swatch distances in normalized RGB. **Interior** compares the fraction of the estimated mask remaining after erosion. **Detail**, **contrast**, **highlight** and **background** compare other bounded image measurements. The code reports a count, median and maximum for each available cue. Missing cues stay unscored. A locked camera suppresses the framing comparison. A chain-specific sample is never scored against the entire image.
- **Review visually.** Check the silhouette at page size and a full-resolution crop of the site of interest. Verify chain identities, residue numbering, labels, intentional cuts, missing atoms and disclosure of any illustrative surfaces. An apparent match in one channel says little about the others.

## Input coverage

The bundled rows are 1MBO, 1LMB, 1AKI in mmCIF, 1LZH and the illustrative myoglobin map. The images show a single-color ribbon, a space-filling structure and two colored chains. The map always uses its contour. A high interior difference against a ribbon is expected. The comparison set keeps the first two references and replaces the third with a photograph-like illustration.

The four matrices used **21 input files and 10 distinct references**. We tested all pairs within each group, 63 trials in total. No case identifier or file name participates in scene design. Each trial used Blender 5.3.0 Cycles on CPU with the native geometry helper. Previews were inspected locally.

- **Panels and labels.** We added [1AKE](https://www.rcsb.org/structure/1AKE), [1AO6](https://www.rcsb.org/structure/1AO6), [1CAG](https://www.rcsb.org/structure/1CAG), [1YSA](https://www.rcsb.org/structure/1YSA), [1ZIH](https://www.rcsb.org/structure/1ZIH) and [2DN2](https://www.rcsb.org/structure/2DN2). We used an [RCSB assembly view of 4INS](https://cdn.rcsb.org/images/structures/pdb/pdb_00004ins_assembly-1.jpeg), the [PDB-101 hemoglobin comparison](https://cdn.rcsb.org/pdb101/motm/41/41-Hemoglobin-hb_JSmol.jpg) and a local render of the [manual cover](../guides/USER_GUIDE.md#13-recreate-the-pdf-cover). Reviewing these results led to the border correction described below. We therefore count this group as development data.
- **Independent check.** We fixed the automatic rules before running [1FXL](https://www.rcsb.org/structure/1FXL), [1K4C](https://www.rcsb.org/structure/1K4C), [1PGB](https://www.rcsb.org/structure/1PGB) and [1TUP](https://www.rcsb.org/structure/1TUP) against three new images. They were an [RCSB assembly view of 2HHB](https://cdn.rcsb.org/images/structures/pdb/pdb_00002hhb_assembly-1.jpeg) and the lead illustrations of [dynein](https://pdb101.rcsb.org/motm/176) and [actin branching](https://pdb101.rcsb.org/motm/275) from RCSB PDB-101. These inputs did not set any automatic thresholds. We later tried an optional line treatment on separate structures. The automatic path leaves this switch off. No public test downloads or user images were added to the software.

| Set | Completed | Trace centers | Palette | Detail | Highlight | Fill | Fill count |
|---|---:|---:|---:|---:|---:|---:|---:|
| Bundled | 15 / 15 | 1,518 | 0.07580 | 0.19000 | 0.06960 | 0.05620 | 15 |
| Comparison | 18 / 18 | 2,776 | 0.06435 | 0.11885 | 0.09545 | 0.05090 | 18 |
| Panels and labels | 18 / 18 | 7,236 | 0.09025 | 0.33115 | 0.21115 | 0.04430 | 12 |
| Independent check | 12 / 12 | 1,392 | 0.10125 | 0.15390 | 0.15555 | 0.08080 | 12 |

The four image columns are median absolute differences. Lower is closer for that individual measurement. All 63 trials retained the input digest, preview size and zero service requests. Each trial had a sampled proximity fraction of 1.0. There were 41,763 position checks in total, including the contour samples. All 12,922 evaluated centers in the 36 trials with ribbons passed the 2.5 Å check. Repeated structures contribute repeated centers. The checks establish neither chain identity nor biological correctness.

**Where the pictures differed.** The bundled density map against a two-chain ribbon had an interior difference of 0.7425. In the panel group a small RNA against the hemoglobin comparison gave a highlight difference of 0.6935. The independent set's largest detail difference was 0.5592 for 1PGB with the actin illustration. Quick kept the input structure, used blue as the main pigment and left out the original labels and filament layout. Outlines and labels in an illustration can contribute to measured detail. A one-chain subject has little basis for reproducing region colors from several unrelated objects. A crop or an explicit choice of chain works better when assignment matters.

## What changed during testing

### Structure and camera

A mixed-chain test exposed a sampling problem. A chain without a recognized backbone lost its check when another chain had anchors. Sampling now chooses the appropriate sites independently for each chain and keeps their input order.

In [1EHZ](https://www.rcsb.org/structure/1EHZ) the initial trace had 62 anchors split across nine stretches. Recognizing modified polymer positions recovered one continuous 76-position trace and left nine ions separate. A second check used [1EMA](https://www.rcsb.org/structure/1EMA). Its six stretches became two. PDB uses [MODRES](https://www.wwpdb.org/documentation/file-format-content/format33/sect3.html) for explicit modifications. The mmCIF reader uses deposited [polymer sequence positions](https://mmcif.wwpdb.org/dictionaries/mmcif_pdbx_v50.dic/Items/_atom_site.label_seq_id.html). Water stays excluded. Studio does not invent coordinates to fill gaps.

The bundled PDB and mmCIF forms of 1AKI agreed on 57 helix and six strand positions. The parser uses [PDB secondary records](https://www.wwpdb.org/documentation/file-format-content/format33/sect5.html) and the mmCIF [struct_conf](https://mmcif.wwpdb.org/dictionaries/mmcif_pdbx_v50.dic/Categories/struct_conf.html) and [struct_sheet_range](https://mmcif.wwpdb.org/dictionaries/mmcif_pdbx_v50.dic/Categories/struct_sheet_range.html) categories. Missing annotations can lead to a geometric illustration. Check the provenance before attributing a secondary structure assignment.

A camera sweep tested all available suggestions on nine bundled files at width-to-height ratios of 0.5, 1, 1.78 and 2.5. All 156 poses passed the pose validator. For non-close-ups the largest projected coordinate extent was 0.921 of a half-frame. A separate post-model fit accounts for displayed mesh thickness. Close-ups intentionally permit clipping. Reframing a locked shot requires the user to change the pose or release the lock.

### Separating missed samples from missing chains

A large surface exposed two errors in a sample-only test. The scene had 2,951,110 evaluated vertices. The first index drew 106,102 samples across 52 mesh objects. It found neighbors for 7,737 of 7,750 tested source positions. On the other 13, a direct Blender closest-point query against each chain's own surface found distances of 1.529–2.635 Å. Restricting the original vertex lookup to the same chain revealed two additional sites that had been counted through other geometry. The new test checked all 15 against their own evaluated faces. All 15 were within the original 4 Å radius. The preview pixels stayed the same.

The first pass uses a separate spatial index for each chain when the mesh tags allow it. A second pass queries Blender only for unmatched sites. Queries take local object coordinates, and Studio checks the returned position in world space after transforms and modifiers. The per-scene ceiling is 4,096 queries and two million triangles across the meshes considered in this second pass. It prevents an expensive fallback from growing with every possible site and object pair. Skipped sites remain unconfirmed and a budget warning appears in the report.

**Controlled displacement.** We made two synthetic, seven-anchor traces offset by only 0.6 Å and rendered them as separately tagged spheres. Both present gave 14 / 14. Moving the second chain 46 Å gave 7 / 14 and zero confirmations from seven face checks. Omitting that chain gave 7 / 14 and a missing-chain warning. One combined mesh gave 14 / 14 with the shared estimate indicated. Moving all displayed geometry 44 Å away failed the pre-render overlap check.

**Deliberately sparse sampling.** We opened nine scenes in Blender and reduced the first-pass sample to a maximum of 96 or 384 vertices per object only in the test. The cases included 1FAT, 1ZIH, 1TUP, 1BNA, the bundled density contour, a straight trace, 4HHB, 1LZH and the large 50-chain surface. The same 16,764 sites were evaluated at each setting. The numbers are counts across nine independent scene budgets.

| Vertex cap per object in test | Vertex hits | Additional face hits | Total confirmed | Scenes reaching a limit |
|---|---:|---:|---:|---:|
| 96 | 9,621 | 4,402 | 14,023 | 1 |
| 384 | 15,666 | 623 | 16,289 | 1 |
| Production sampling | 16,749 | 15 | 16,764 | 0 |

At both reduced settings the largest structure reached the triangle ceiling. The other eight recovered all sampled positions. The 96 and 384 caps deliberately create misses and are not application settings. These checks cannot detect a swapped chain label when the geometry and label happen to agree spatially.

### Large chain lists

We generated a 72-chain coordinate fixture with four anchors per chain. We hid chain index 70 and showed only one sphere for chain index 68. The nearest two sites on that second chain fell within 4 Å of the sphere. The original total was 282 / 288, yet the report kept only indices 0–63 and issued no missing-chain warning. The combined fraction hid an entire missing component.

The revised report counts every chain. It retains at most 64 individual rows, prioritizing the lowest fractions and breaking ties by source order. The desktop sorts these rows by fraction. The same scene now identified 0 / 4 sites near index 70 and 2 / 4 near index 68. The camera matrix, source digest and decoded pixels stayed identical. The test also illustrates a limitation. A nearby sample can count without a dedicated sphere.

We repeated the test with preview sharing disabled over MCP. A local script restored both chains after the client checked their original indices. The next report showed 288 / 288, no partial chains and no unmatched chains. The server refused image requests. A separate 130-chain input yielded consecutive indices in pages of 64, 64 and two. Invalid offsets were rejected. Only the local interface needs to join these indices to the saved chain names.

![The 1LMB chain checks after reopening a four-chain batch result](../images/chain-checks.png)

For this four-chain case, the desktop showed 20, 20, 87 and 92 tested sites. All 219 were close to the evaluated geometry. Visibility still requires inspection. [How to read the report](../guides/AI_STUDIO.md#inspect-the-result) · [Paging in MCP](../guides/MCP.md#tool-sequence)

### Sparse selections

Three-sample 464 × 464 studies compared a fixed Gaussian width of 1.08 Å with a width selected from the median intact anchor spacing. Half the typical spacing is bounded to 1.08–2.2 Å. Cross-chain steps, breaks and implausibly long gaps are excluded. The comparison used the bundled space-filling reference. Smaller interior differences indicate more similar projected solidity.

| Selection | Anchors tested | Fixed | Adaptive |
|---|---:|---:|---:|
| 1LZH Cα | 258 | 0.7042 | 0.0220 |
| 1UBQ Cα | 76 | 0.5288 | 0.0679 |
| 1BRS Cα | 588 | 0.7130 | 0.0310 |
| 1BNA sugar anchors | 24 | 0.7227 | 0.1626 |
| 1EHZ sugar anchors | 76 | 0.7376 | 0.3977 |

Each control used the same input as its paired study. For the 1MBO full-atom control, changing only the anchor-width rule left the preview digest unchanged. The sparse RNA example still differed substantially. Smoothing is a display choice and cannot reconstruct a missing atomic surface.

### Background and silhouette

The first test with flat, pale background samples recovered a default gray for all three colors. A faint subject on even paper was also lost. Studio now keeps the measured endpoints of a background-only patch and uses an adaptive foreground threshold only above measured border noise, with substantial local support. If a flat swatch also controls the pigment, Studio leaves the canvas to a separate sample or the default light background.

A diagnostic sweep used solid, faint, empty, lightly speckled, gently graded and thin-ring fixtures with three noise levels, three aspect ratios and PNG, JPEG and WebP encoding. The first adaptive threshold missed one noisy ring in 162 probes. The revised rule recovered 162 of 162. A second seed, four new sizes, changed hues and noise levels gave 216 of 216. A positive check required both normalized spans within 0.08 of the ideal. The three empty-background classes had to return no framing cue. These fixtures exercise threshold behavior in controlled images. They do not estimate photographic accuracy.

Four CPU renders using 1AKI, 1LZH, 1ORC and 1MBO reproduced all three channels of the requested light canvas at the median of the outer five rows. A busy background still requires inspection. On one illustration the focus mask reduced estimated width and height from 0.984 × 0.976 to 0.417 × 0.591. A crop is often the most reliable fix for text, panels or multiple focal subjects.

The first round on the six additional structures and three images completed all 18 previews. Visual review caught a problem that the completion checks missed. The labeled, two-panel hemoglobin comparison filled the frame. Studio treated a blue part of the molecule as the background and inferred a solid surface. The revised check detects a varied border that a background gradient cannot explain. Studio then keeps usable pigment and finish cues, skips shape, paper and framing, and suggests a crop with a clear margin. In the repeat run all six uses of the comparison changed. The other twelve preview digests stayed identical. The unmeasured cases account for the smaller fill count in the table.

### Surface detail and light

The first screen covered six structures, four geometry options, three adjusted width and threshold pairs and three material or illumination variants. We rendered all 60 previews at 464 × 464 and three samples. Simply reducing Gaussian width left openings in some small structures. Aggressive rim lighting improved detail while exaggerating highlights. The smooth reference lost fidelity under every sharpening variant.

The final rule takes relief only from the **Shape style** sample of a solid subject. Reducing the Gaussian width from σ to σ′ also changes the threshold from `L` to `L ** ((σ / σ′) ** 2)`. This preserves the theoretical radius for one isolated atom. Overlapping kernels can still change the visible surface. The sampling grid limits sharpening. Sparse backbone widths and contours take precedence. A whole-scene light sample can soften the key and rim on detailed surfaces. A chain-only sample cannot request a global lighting change.

For paired controls the first six cases were 1UBQ, 1MBO, 1BNA, 1D66, 1CRN and 1EHZ. We added 1GFL, 4HHB, 1LZH, 1TIM, 1FAT and 1LMB, then compared two softer lighting options and repeated all twelve studies with the integrated settings. The five references included a busy illustration, two alpha plates, a space-filling view and a smooth contour. Each pair kept the same coordinates, image, resolution, sample count and camera policy. Automatic mesh fitting could move the camera slightly.

| Mean absolute cue difference across 12 pairs | Original surface | Relief only | Relief with light adjustment |
|---|---:|---:|---:|
| Palette | 0.0979 | 0.0976 | 0.0949 |
| Background | 0.0071 | 0.0071 | 0.0071 |
| Contrast | 0.1209 | 0.0932 | 0.0946 |
| Highlight | 0.1517 | 0.1892 | 0.1651 |
| Detail | 0.1916 | 0.1385 | 0.1392 |
| Interior | 0.1445 | 0.1011 | 0.1012 |
| Fill | 0.0526 | 0.0552 | 0.0557 |

The nine affected studies all reduced the detail difference. RGB pixels for two smooth examples and one anchor-only example stayed identical. Every case had a sampled proximity fraction of 1.0. Highlight and fill still regressed on average relative to the original surface. A multicolor reference can carry highlight and hue differences across objects that have no counterpart on the input. Use a chain-specific sample or a local edit when the assignment matters. The runs measure selected image cues, without a learned score or an independent human preference study.

### Optional illustrated edges

Two ink treatments were compared with ordinary shading on eight inputs. These were a protein surface, a modified RNA ribbon with bases, a cutaway, DNA atom spheres, a map contour, a mixed ribbon, a multichain surface and a backbone-only surface. We selected the softer transition with more flat pigment. It changes the material seen by camera rays. The underlying shader still controls reflected light. The transition uses the viewing angle relative to the surface. It adds no shells, duplicated outlines or postprocessing outside Blender.

We repeated the paired renders with the integrated switch and added four inputs. The 12 cases used 1UBQ, 1EHZ, 1MBO, 1BNA, the bundled map, 1LMB, 4HHB, 1LZH, 1D66, 1D3Z, 1CRN and 1EMA at 584 × 454 with five samples. All 12 pairs retained the source digest, vertex count and camera matrix. The eight original pairs reproduced the preview digests of the chosen treatment and the unmodified controls. These are separate checks from the automatic matrices.

After implementation, we reran the 63 automatic studies above with the switch off. All 63 source digests, camera matrices, cue reports and decoded RGBA images matched the pre-switch studies. Blender writes timing metadata into each PNG. The comparison used decoded pixel arrays to exclude this variable.

Try **Illustrated edges** for round atoms or surfaces. The line width depends on the local curve. A thin sheet can darken almost completely when viewed edge-on. The effect cannot detect contacts or replace a bond graph. Studio leaves it off by default. Add `--ink` to the offline matrix command to examine this setting with your own inputs.

### Earlier exploratory comparisons

Thirteen common inputs were repeated during the first three material and lighting experiments. Mean available cue differences changed from 0.1151 to 0.1139 to 0.1083. Mean palette error improved from 0.0744 to 0.0653. Highlight error initially increased from 0.1564 to 0.1733 before falling to 0.1380. Interior error increased slightly from 0.2267 to 0.2281. These were development iterations with different inputs and objectives from the matrices above. The application does not use the pooled mean to rank user images.

## Review and distribution checks

### Visual review and selection

With full surfaces we paired the same camera, geometry and source with and without a transparent window. The tests used 1MBO, [4HHB](https://www.rcsb.org/structure/4HHB) and 1UBQ. The first two exposed groups. The last had no eligible group and RGB pixels were identical. At pixel (322, 217) in a 640 × 442 1MBO study, the nearest residue on the opaque surface was ALA 71. Picking through the window reached the HEM group at 155. Changing only the selected object from `#DA7840` to `#D336AA` moved its rendered RGB sample from (191, 103, 66) to (180, 63, 136). The original preview and camera were preserved. The reported nearest residue is a spatial hint. It does not assign a chemical surface.

A second series included [1BNA](https://www.rcsb.org/structure/1BNA), 1EHZ, 4HHB, [1CRN](https://www.rcsb.org/structure/1CRN), [1TIM](https://www.rcsb.org/structure/1TIM) and 1EMA, plus model 6 of 1D3Z, a Cα-only input, a reference rectangle, a single chain, a locked off-center shot and a strided map. It also included a local 78,256-atom, 50-chain file and four synthetic cases. These covered a single site, a chain with no trace, a small fragment with explicit bonds and a straight trace. All 17 local studies produced one preview with the requested dimensions and preserved source identity. After adding the chain-specific face check we repeated all 17. Source digests, camera matrices and decoded RGBA values stayed identical in every pair. This stress check does not place an upper bound on usable inputs.

A scripted local planner and reviewer drove real Blender renders with a fixed camera and no shared reference pixels. Composition, appearance and detail each received one 768 × 486 preview. The final review also received a metadata-free 512 × 512 detail from the 1367 × 865 scene. The fixture returned 3, 5 and 4 on purpose. Studio selected v02 and left export pending. This measures the review sequence and selection behavior. It establishes no performance figure for a remote model.

### Integration checks

- Used the actual 1.3.0 Linux AppImage to create a six-tool MCP project in temporary storage. The new 13-tool server opened the archived scene, rejected an unapproved export, created a new illustrated surface as v02 and edited the old v01 scene directly for v03. The SHA-256 digest of every original v01 file and the coordinates stayed unchanged.
- Used a locally installed Codex CLI with a loopback response fixture and a private configuration directory. The CLI saw the 13-tool MOLVIZ namespace, requested one illustrated preview and polled to completion. No cloud account or paid model request was used. The application itself still requires the user's chosen model service for fresh model-written scripts.
- Ran **358 Python tests plus 12 subtests** with native geometry and **357 plus 12 subtests** with forced Python geometry. The latter skipped the native-only check. The frontend passed **21 tests**. Dependency consistency and Python lint checks passed.
- Invoked all 13 tools over stdio with the Python MCP client against **each AppImage**. Checked a restricted grant, script preflight, automatic preview, cancellation after v01, retry, preview access, detail, scene edit, version comparison and approval of v01 only. Exporting v02 was refused. After revocation the connection could no longer inspect status. A new project edited the saved scene with image sharing off. It returned aggregate component evidence and refused image, detail and pixel-comparison calls.
- Used the standalone CLI to assign two colors and a shared lighting cue from the [sample specification](../guides/CLI.md#sample-a-reference) to 1LZH. The 480 × 370 study produced an illustrated surface, the selected scene rendered at 721 × 509 and Lite rebuilt a 388 × 512 ribbon from the same archived coordinates. A deliberately invalid middle file in a three-input batch failed independently. Both valid studies finished, and the CLI returned a nonzero status for the partial batch.
- Both final AppImages passed their desktop verification separately on an Xvfb display with WebKitGTK and WebGL2. Each produced 18 UI captures and 16 job records. Thirteen jobs completed and three were deliberately cancelled. The checks included camera locks, selections from one image, report and detail, recoloring, a 1280 × 720 export, close protection, batch restart, chain labels after reopening, Library and rebuilding with illustrated edges turned off. The 32 entries in the verification records agreed. All six pairs of AI Studio results had the same source digest, dimensions and decoded RGBA values.
- Installed the wheel in a temporary directory and rendered a 440 × 340 illustrated surface. The 129 sampled 1AKI anchors all had nearby mesh. The source ZIP was unpacked into an empty directory and tested with the Python geometry fallback. Rebuilding the frontend there using the installed project dependencies reproduced the packaged web files byte for byte.

### Concurrent cancellation

Four groups of three independent clients rendered a 1LMB surface, a 1MBO ribbon and a map. In the first three groups, a single operator cancelled one task during construction or rendering and then restarted it. Signal tracing recorded three termination requests to individual worker process IDs. The other six tasks in these groups completed without cancellation. A fourth group ran without interruption. All twelve projects ended with a single v01 preview, no pending staging directory and no export. For each input, all four decoded images matched. These trials test cancellation isolation. They do not identify the sender of a signal from a previous process.

### Release checks on CUDA

The v1.3.1 release candidates ran in an independent WSL session with GPU access. The full AppImage used its bundled Blender for a Quick study of 1MBO, with illustrated edges, a surface window and the bundled chain-color reference. It produced a 640 × 432 preview and final PNG, editable scene and Python program. Lite used an external Blender 5.3.0 for a 560 × 416 ribbon preview of 1AKI mmCIF. Both executables reported native geometry. The render logs named CUDA on an NVIDIA GeForce RTX 3060 Laptop GPU. Neither project made a model call.

These runs verified the two packaged rendering paths on this device. They do not measure CUDA speed or establish equivalence with the CPU matrix.

### Limits of the original CPU run

Blender 5.3.0 rendered on CPU under Linux with process isolation. The WSL session had no accessible `/dev/dxg` and `nvidia-smi` reported an NVML initialization error. The original matrix therefore covers CPU rendering only. The AppImages extracted their runtimes automatically because mounting with FUSE was unavailable. Studio used its embedded Blender. Lite used a separate local Blender 5.3.0.

Some parallel test processes ended with exit status 143 during rendering, including one matrix interrupted on its fifteenth preview. No application exception appeared in those logs and the memory controller recorded no out-of-memory kill. The source of the signal is unresolved. The complete desktop checks passed in separate runs. Interrupted matrices were repeated in fresh folders and only complete runs contribute to the tables. The tests cover local behavior and a bounded collection of examples. They do not guarantee identical output across devices or equivalent performance with an online model.
