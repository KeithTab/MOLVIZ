"""Compare PNGs in sRGB sample space with a 7x7 uniform-window RGB SSIM."""

import json
import sys
from pathlib import Path
import bpy
import numpy as np

if not __package__:  # Blender runs this file directly.
    sys.path.append(str(Path(__file__).resolve().parents[2]))

from molviz.paths import STRUCTURES
from molviz.structures import load_recipe_structure
from molviz.evaluation.validators import validate_scene
from molviz.evaluation.style_checks import STYLE_CHECKS, measure


def pixels(path):
    image = bpy.data.images.load(str(path))
    image.colorspace_settings.name = "Non-Color"
    w, h = image.size
    buf = np.empty(w * h * 4, dtype=np.float32)
    image.pixels.foreach_get(buf)
    return buf.reshape(h, w, 4).astype(np.float64)


def box_mean(rgb):
    prefix = np.pad(rgb.cumsum(0).cumsum(1), ((1, 0), (1, 0), (0, 0)))
    return (prefix[7:, 7:] - prefix[:-7, 7:] - prefix[7:, :-7] + prefix[:-7, :-7]) / 49


def ssim(a, b):
    if a.shape != b.shape:
        raise ValueError(f"Image dimensions differ: {a.shape}, {b.shape}")
    x, y = box_mean(a), box_mean(b)
    var_a = (box_mean(a * a) - x * x) * 49 / 48
    var_b = (box_mean(b * b) - y * y) * 49 / 48
    cov = (box_mean(a * b) - x * y) * 49 / 48
    return float(
        np.mean(
            (2 * x * y + 0.0001)
            * (2 * cov + 0.0009)
            / ((x * x + y * y + 0.0001) * (var_a + var_b + 0.0009))
        )
    )


def compare(reference, report):
    work = Path(bpy.data.filepath).parent
    manifest = json.loads((work / "scene.json").read_text())
    r = manifest["recipe"]
    provenance = json.loads((work / "provenance.json").read_text())
    structure = load_recipe_structure(STRUCTURES / provenance["input_file"], r)
    scientific = validate_scene(structure, r) == manifest["checks"]
    actual = pixels(work / manifest["image"])
    if r["id"] in STYLE_CHECKS:
        metrics, appearance = measure(r, manifest["checks"], actual, structure)
    else:
        expected = pixels(reference)
        score = ssim(actual[:, :, :3], expected[:, :, :3])
        metrics = dict(ssim=score, identical=bool(np.array_equal(actual, expected)))
        appearance = score >= 0.98
    external = bpy.utils.blend_paths(absolute=True)
    # Ignore the images read by this check when auditing the saved scene.
    external = [
        p
        for p in external
        if Path(p).resolve()
        not in {reference.resolve(), (work / manifest["image"]).resolve()}
    ]
    technical = (
        list(actual.shape[:2][::-1]) == r["render"]["resolution"]
        and not external
        and manifest["render_seconds"] <= 180
    )
    report.write_text(
        json.dumps(
            dict(
                **metrics,
                science=scientific,
                technical=technical,
                passed=scientific and technical and appearance,
            )
        )
    )


if __name__ == "__main__":
    from molviz.rendering.renderer import run_background

    run_background(lambda: compare(*map(Path, sys.argv[-2:])))
