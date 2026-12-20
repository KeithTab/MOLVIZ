"""Bounded local scene evidence and phase-specific feedback for visual review."""

import hashlib
from io import BytesIO
import math

from molviz.reference.analysis import analyze, channels
from molviz.reference.transfer import measurements

PHASES = (
    ("composition", "Check subject visibility, whole-chain coverage and composition. Protect a locked view."),
    ("appearance", "Check the assigned color, material, lighting and depth cues. Preserve working geometry."),
    ("detail", "Check surface detail, silhouette artifacts, fine edges and occlusion. Prefer small corrections."),
)


def phase(index, rounds):
    if rounds == 1:
        return dict(id="overall", focus="Assess the entire design including composition, appearance and fine detail.")
    step = 0 if index == 1 else 1 if index < rounds or rounds == 2 else 2
    name, focus = PHASES[step]
    return dict(id=name, focus=focus)


def _distance(first, second):
    return math.dist(channels(first), channels(second)) / (255 * math.sqrt(3))


def _appearance(items, observed, locked):
    results = []
    for i, item in enumerate(items, 1):
        ref = measurements(item)
        if ref["target_chain"]:
            # Whole-frame measurements cannot identify a particular chain.
            results.append(dict(reference=i, scope="chain", deltas={}))
            continue
        delta = {}
        if ref.get("palette"):
            delta["palette"] = sum(min(_distance(c, d) for d in observed["palette"])
                                   for c in ref["palette"]) / len(ref["palette"])
        if "background" in ref and observed.get("mask") != "ambiguous":
            delta["background"] = sum(_distance(ref[k], observed[k])
                                      for k in ("background", "background_top")) / 2
        for key in ("contrast", "highlight", "detail", "interior"):
            if key in ref and key in observed:
                delta[key] = abs(ref[key] - observed[key])
        if not locked and "span" in ref and "span" in observed:
            delta["fill"] = abs(max(ref["span"]) - max(observed["span"]))
        results.append(dict(reference=i, scope="scene", deltas={k: round(v, 4) for k, v in delta.items()}))
    return results


def detail_point(preview, resolution):
    """Maximize visible edge content in a native-sized inspection window on the preview."""
    import numpy as np
    from PIL import Image

    with Image.open(BytesIO(preview.thumbnail), formats=("PNG",)) as image:
        rgba = np.asarray(image.convert("RGBA"), dtype=float)
        rgb = rgba[:, :, :3] * (rgba[:, :, 3:] / 255)
    h, w = rgb.shape[:2]
    dx, dy = np.gradient(rgb, axis=(0, 1))
    energy = np.minimum(50, np.linalg.norm(dx, axis=2) + np.linalg.norm(dy, axis=2))
    width = min(w, max(1, round(w * 512 / resolution[0])))
    height = min(h, max(1, round(h * 512 / resolution[1])))
    integral = np.pad(energy, ((1, 0), (1, 0))).cumsum(0).cumsum(1)
    values = (integral[height:, width:] + integral[:-height, :-width]
              - integral[height:, :-width] - integral[:-height, width:])
    # Prefer the center among uniformly detailed regions, including flat swatches.
    rows, cols = np.nonzero(values >= .99 * values.max())
    i = np.argmin((rows + (height - h) / 2)**2 + (cols + (width - w) / 2)**2)
    return [float((cols[i] + width / 2) / w), float((rows[i] + height / 2) / h)]


def report(state, folder, details):
    """Avoid grading unavailable evidence as a pass or a failure."""
    geometry = details.get("geometry", {})
    support = geometry.get("support")
    sight = geometry.get("hetero_sightlines")
    locked = bool(state["settings"]["camera"])
    result = dict(camera_locked=locked, parts=geometry.get("parts"), support=support, hetero_sightlines=sight, notes=[], comparisons=[])
    notes = result["notes"]
    for i, item in enumerate(state.get("references", []), 1):
        if (item["profile"].get("mask") == "ambiguous" and
                {"representation", "background", "framing"}.intersection(measurements(item)["roles"])):
            notes.append(f"Reference {i} has no reliable border. Shape, background and framing were not measured. "
                         "Try a crop with one subject and a clear margin.")
    if locked and geometry.get("outside_frame"):
        edges = ", ".join(geometry["outside_frame"])
        notes.append(f"Some geometry extends beyond the locked frame ({edges}). "
                     "For a wider view, zoom out in 3D or unlock the camera and rebuild.")
    if details.get("illustrated_edges"):
        notes.append("Illustrated edges follow the viewing angle. Lines can vary in width and do not indicate bonds.")
    if geometry.get("adaptive_surfaces"):
        notes.append("Anchor-only surface width follows the observed spacing. It is an illustrative envelope.")
    if (state.get("action") in ("quick", "restyle") and state.get("input", {}).get("summary", {}).get("source") == "map"):
        notes.append("The density contour supplies the geometry. Reference shape and atom styles do not apply.")
    if geometry.get("section"):
        notes.append("The cut edge marks a view-dependent section of an illustrative envelope.")
    if geometry.get("base_plates"):
        count = geometry["base_plates"]
        notes.append(f"{count} nucleotide plate{'s' if count != 1 else ''} drawn from complete rings. "
                     "Sugar stems are schematic. Base pairs are not inferred.")
    summary = state.get("input", {}).get("summary", {})
    if summary.get("conformer"):
        notes.append("The selected 3D record supplies the atoms and bonds. No chemical validation was performed.")
    if geometry.get("cutaway"):
        notes.append("A transparent window is active. Sightlines below treat surfaces as opaque.")
    elif state["settings"].get("reveal"):
        notes.append("No transparent window applied. Select a surface and a structure with a multi-atom hetero group.")
    if not support:
        notes.append("Coordinate proximity was not checked for this version.")
    else:
        if support.get("face_limited"):
            notes.append("Face recheck limit reached. Some sites have only a sampled proximity estimate.")
        if support["nearby"] < .65 * support["tested"]:
            notes.append("Some source regions have little nearby mesh. Check for an intended partial selection or an offset.")
        if any(c["nearby"] == 0 for c in support["chains"]):
            notes.append("One or more sampled chains have no nearby mesh. Check which chains should be shown.")
        if support["trace_points"] > support["aligned_trace_points"]:
            notes.append("Some evaluated ribbon centers moved away from their source anchors.")
    if sight and not sight["in_frame"]:
        notes.append("No sampled non-water hetero positions are in frame.")
    elif sight and not geometry.get("cutaway") and sight["first_hit_within_2A"] < .2 * sight["in_frame"]:
        notes.append("Few sightlines reach the hetero positions. Check visibility if these groups are important.")
    try:
        preview = analyze(folder / "render.png", accents=True)
        observed = preview.profile
        result["preview_digest"] = hashlib.sha256(preview.thumbnail).hexdigest()
    except ValueError:
        notes.append("No reliable foreground measurement is available.")
    else:
        result.update(appearance=measurements(dict(profile=observed)),
                      comparisons=_appearance(state.get("references", []), observed, locked))
        if not locked and "span" in observed and max(observed["span"]) < .45:
            notes.append("The estimated subject occupies less than half the frame on both axes.")
        if observed.get("mask") == "focus":
            notes.append("The silhouette estimate uses sharp regions on a varied backdrop. Check the framing visually.")
        if observed.get("mask") == "low_contrast":
            notes.append("The subject has low contrast against the background. Inspect the edges at output size.")
        if "span" not in observed:
            notes.append("No distinct silhouette detected. Check subject and background contrast.")
    return result


def compare_versions(before, after):
    """Compare two versions from the same snapshot, without treating a closer color as a better figure."""
    a, b = before.get("quality", {}), after.get("quality", {})
    first = {item["reference"]: item["deltas"] for item in a.get("comparisons", [])}
    differences = []
    for item in b.get("comparisons", []):
        index, current = item["reference"], item["deltas"]
        previous = first.get(index, {})
        delta = {key: round(current[key] - previous[key], 4) for key in current if key in previous}
        if delta:
            differences.append(dict(reference=index, change=delta))

    def covered(v):
        support = v.get("support") or {}
        if support.get("tested"):
            return round(support["nearby"] / support["tested"], 4)

    identical = None
    if a.get("preview_digest") and b.get("preview_digest"):
        identical = a["preview_digest"] == b["preview_digest"]
    return dict(before=before["id"], after=after["id"], same_preview_pixels=identical,
                nearby_fractions=[covered(a), covered(b)], differences=differences,
                guide="Negative changes mean smaller measured differences to the reference. "
                      "These numbers do not rank scientific validity or artistic quality.")


def public_report(version, share):
    """Geometry contains only aggregate evidence. Pixel-derived feedback follows preview consent."""
    quality = version.get("quality", {})
    keys = ("camera_locked", "parts", "support", "hetero_sightlines")
    if share:
        keys += ("appearance", "comparisons", "notes")
    return {key: quality[key] for key in keys if key in quality}
