# Luminous Lab studio material study (archived)

1. **Collect.** The author's chapter list covers structure selection, a protein material, a separate DNA material, camera settings and environment lighting. The source is the January 2022 Cycles tutorial. [Simple materials for biochemical Blender content](https://www.youtube.com/watch?v=snGM6pFXCRc)
2. **Map.** Translate the separation of subject material and lighting to represent.material and stage.build_stage. Use a measured structure for the subject. The chapter metadata establishes the method scope. Shader values below are original choices.
3. **Filter.** Omit background emitters, third-party sky assets and DNA components absent from the selected structure. Only the Cα representation is visible.
4. **Rebuild.** Select centered 1MBO, the original amber material #CC854E and dark background #1B202B. Key, fill and rim coefficients are 48, 16 and 72 times the squared scene radius. Cycles uses twelve samples and AgX.
5. **Verify.** The first run exposed an unnecessarily strict two-color minimum. Allowed a single-color palette and rerendered. The amber highlights and darker inner turns separate adjacent helices; both termini and margins remain visible.
6. **Freeze.** The original Amber studio preset recorded these choices. Version 0.7 retired that preset.
7. **Reuse.** The same Layer Weight ramp, area-light builder and camera fitting functions serve the other cover recipes.
8. **Deliver.** Earlier runs retain their full recipe in the scene manifest.
