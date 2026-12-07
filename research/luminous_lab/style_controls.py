"""Render paired images of the new project styles with one visual technique toggled."""

import json
import sys
import tempfile
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from controls import compile_scene, pixels, run_background


def proof(path):
    scene = bpy.context.scene
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    return pixels(path)


def contrast(image):
    h, w = image.shape[:2]
    y, x = np.ogrid[:h, :w]
    radius2 = (x / w - 0.5) ** 2 + (y / h - 0.5) ** 2
    luma = image[:, :, :3] @ np.array([0.2126, 0.7152, 0.0722])
    return float(luma[radius2 < 0.22**2].mean() / luma[radius2 > 0.45**2].mean())


def main():
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder)
        compile_scene("design_site_macro_v1")
        lit = proof(path / "lit.png")
        bpy.data.objects["Site light"].hide_render = True
        unlit = proof(path / "unlit.png")
        light = [contrast(unlit), contrast(lit)]

        compile_scene("chemistry_shadow_v1")
        shadow = proof(path / "shadow.png")[:, :, 3]
        bpy.data.objects["Contact shadow receiver"].hide_render = True
        plain = proof(path / "plain.png")[:, :, 3]
        shadow_pixels = int(((plain < 0.01) & (shadow > 0.12)).sum())

        compile_scene("biochemistry_inner_fold_v1")
        both = proof(path / "both.png")
        for obj in bpy.context.scene.objects:
            if obj.get("role") == "cartoon":
                obj.hide_render = True
        shell = proof(path / "shell.png")
        fold_pixels = int(
            (np.max(np.abs(both[:, :, :3] - shell[:, :, :3]), axis=2) > 0.12).sum()
        )
    result = {
        "center_to_edge_luma_off_on": light,
        "shadow_pixels_outside_subject": shadow_pixels,
        "visible_fold_changed_pixels": fold_pixels,
    }
    # On the light backdrop the site lamp lifts the center from below the edge luminance to above it.
    assert light[0] < 1 < light[1] and light[1] / light[0] > 1.1, result
    assert shadow_pixels > 200 and fold_pixels > 150, result
    print(json.dumps(result), flush=True)


if __name__ == "__main__":
    run_background(main)
