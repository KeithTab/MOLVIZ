# MOLVIZ user guide

## Make your first figure

AI Studio opens on myoglobin. You can make a complete figure with the bundled structure, without a model account or a reference image.

![The AI Studio opening view with Inputs, 3D view and Design](../images/studio.png)

1. Launch **MOLVIZ Studio** on Linux. For a first installation, see [Desktop setup](DESKTOP.md).
2. In **Design** on the right, select **Quick**. Leave **Representation** on **Automatic**.
3. In **Inputs**, choose **1280 × 720**. Open **Advanced settings** and try 8 samples and **Automatic** for the device.
4. Keep **Review before export** on. Choose **Create local preview**. The center panel switches to **Preview** when the render is ready.
5. If the result looks right, select **Export v01**. Wait for **Final** before using **Save** to copy the finished PNG.

Most examples use the bundled protein–DNA complex `1LMB`. The screenshots show an inexpensive two-sample trial. Increase the sample count for the finished figure.

## Import and frame a structure

Select **Import structure**, enter `1LMB` and choose **Load structure**. Browse for a local PDB, mmCIF, 3D MOL/SDF or MRC/MAP file. An uncached PDB or EMDB accession requires a network connection.

![Four chains in a locked perspective view of 1LMB](../images/reference.png)

Check the chain buttons first. **All chains** restores the assembly in the selected file. On mixed inputs, **Trace sites** counts protein Cα and nucleic acid C4′ positions. Hover over the number to see the split.

| Gesture | Effect |
| --- | --- |
| Drag / right-drag / Shift-drag | Orbit / pan / roll |
| Scroll or use + and − | Zoom |
| Double-click a displayed anchor | Center the view there |
| B / 0 | Broadside, when available / fit the structure |

Choose **Views** for suggested angles. Adjusting the view enables **Lock 3D camera**. Check it again after switching chains or reloading a structure. A locked camera keeps your framing when you add a reference.

## Model a small molecule

Select **Import structure** and browse to a local `.mol` or `.sdf` containing 3D coordinates. Studio detects the format. For a file without a recognized suffix choose **3D MOL / SDF**.

![The second record in a small SDF displayed with the Ball and stick guide](../images/molecule.png)

1. Check **Atoms** and **Bonds**. For a multi-record file, choose **Molecule record** and press Enter. Numbering begins at 1. Changing the record resets the camera.
2. Select **Quick**. Choose **Ball & stick** to see the supplied connectivity or **Space filling** to compare the occupied volumes. With no bonds, **Automatic** shows separate atoms.
3. Orbit until the important features are visible. Check **Lock 3D camera** and choose **Create local preview**. Check for overlaps before export.

If **Check framing** appears after switching views, open **Preview report**. Space filling can extend beyond the locked frame. Zoom out or unlock the camera and rebuild if you want the whole molecule.

Use a verified 3D conformer. Studio keeps recorded hydrogen atoms and skips bond inference. It cannot turn a flat drawing into a 3D structure. See [geometry conventions](AI_STUDIO.md#read-the-geometry) for supported bond types and display limits.

## Sample a reference

Select **Choose reference image**. Use PNG, JPEG or WebP. Click the channel summary beneath the thumbnail to control how the image affects your design.

![Reference selection with a crop and individual appearance channels](../images/channels.png)

1. Drag a rectangle around the part you like. Keep labels, scale bars and unrelated panels outside the crop.
2. For a first pass, choose **Whole scene** and leave only **Colors** and **Lighting** active. **Apply reference** updates the current sample.
3. To borrow a different finish from the same image, reopen it, change the crop and channels, then choose **Add as sample**. Each crop uses one of the three slots.
4. To color just one polymer, choose a chain under **Apply to**. Chain targets support **Colors**, **Finish** and **Shape style**.

A reference guides appearance. The imported coordinates define the subject. Leave **Framing** off, or keep the camera locked, when an image has a composition you do not want to adopt.

## Choose a design and preview

The right panel can create a local design, send a brief to a configured model, or prepare an external agent project. Each route returns its results to the same workspace.

![The 1LMB local preview with two samples of the same reference](../images/study.png)

- **Quick** works locally. Try **Ribbons & bases** for a fold, **Beaded trace** for anchor sites or **Cutaway** to see the interior. **Surface** and **Atoms** show bulk. **Illustrated edges** adds outlines.
- **Model** accepts a written brief or a reference. Open the gear to configure **Model services**. Review what you are sharing before **Start design**.
- **MCP** prepares a project for a connected client. Choose image permissions before **Prepare project**. See the [MCP guide](MCP.md).

For this example, select **Quick**, enable **Illustrated edges** and create the preview. Check that both protein chains and the DNA remain visible. Change the 3D view and choose **Rebuild local preview** if the subject needs more space.

## Compare and revise

Use **Compare** to inspect the reference against a selected version. Drag the divider across the image. Look for changes in silhouette, contrast and empty space before adjusting fine detail.

![The comparison slider after a deliberately strong background edit](../images/compare.png)

- In **Preview**, use the material editing control and pick a visible surface or background. Choose a color and **Create edited preview**. This preserves the previous version and uses no model calls.
- For a larger change, try another representation in **Quick** or ask **Model** for a specific revision. Follow **Open parent** to return to an earlier job.
- Open **Preview report** for the recorded camera state and geometry checks. Use the detail tool to inspect a small area at output scale. **Code** shows the Blender program.

In this example the orange background makes the orange chain harder to separate. A pale neutral background would be a better choice for that chain. Use the comparison to decide which version to export.

## Export and find your work

Choose a thumbnail in **Versions** and select **Export** for that version. When rendering finishes, check **Final** at full size. Use **Blender** to edit the saved scene, or **Save** to copy `render.png`, `scene.blend` or `program.py`.

![The Projects dialog with a preview, a material edit and an export](../images/projects.png)

Open **Projects** and search by structure, name or status. Star a project or a version you want to find later. **Favorites** filters the list. The **+** button in Inputs starts a new project.

The default workspace is `~/Documents/MOLVIZ`. The folder icon opens the current job. An export stores its finished files under `output/final/`. A preview has a numbered folder such as `output/v01/`. Preserve the entire job to keep the source snapshot and history.

Projects lists AI Studio jobs. For a missing project, verify **Workspace settings** and clear the search and Favorites filter. Earlier recipe jobs remain on disk and open with the [previous application](DESKTOP.md#moving-from-131).

## Troubleshoot a figure

| Symptom | First check |
| --- | --- |
| I cannot see Inputs or Design | Use the side-panel buttons. On a narrow display, open one panel at a time. |
| The subject is missing | Return to **3D view**, press **0** and check the chain or map contour. Fit the view again after changing resolution. |
| The render has a different angle | Enable **Lock 3D camera**, create a new preview and check **Preview report**. A new representation can extend beyond the guide. |
| A ligand or base is absent | Check the chain and coordinates. A plate needs a sugar anchor and a complete ring. |
| A molecule has no sticks | Check the record, the supplied bond table and the selected representation. |
| A map looks empty | Set a contour level appropriate to that map, reduce **Stride** and click **Update contour**. |
| The render takes too long | Try a smaller output, fewer samples or a simpler representation. Check the time limit in Advanced settings. |
| CUDA or OptiX fails | Try **Automatic**, then **CPU**. Check the Blender path in the gear menu and the device reported in the job events. |
| A model rejects an image | Disable image sharing or select a model that accepts images. Quick remains available. |
| I have a preview but no final folder | Pick a version and export it. A preview saved with **Save** is still at preview resolution. |

### Before publication

Verify chain identity, orientation, the displayed conformer and any labels against the input. Check lighting at the intended print size. Artistic surfaces, edges and proximity reports cannot establish a chemical interaction. Archive the final scene, original input, reference rights and the accompanying provenance file.

For model request budgets, repeatable camera control and file recovery, see the [scene design handbook](AI_STUDIO.md).
