"""Small, bounded foreground estimates for Studio. Never infer coordinates from an image."""

import numpy as np
from PIL import Image, ImageFilter


def _filter(mask, operation):
    image = Image.fromarray(mask.astype(np.uint8))
    return np.asarray(image.filter(operation), dtype=bool)


def _substantial(mask, residual):
    """Discard scattered edge noise, retaining multiple large, disconnected subjects."""
    left = set(zip(*np.nonzero(mask)))
    parts = []
    while left:
        part = [left.pop()]
        for y, x in part:
            for neighbor in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                if neighbor in left:
                    left.remove(neighbor)
                    part.append(neighbor)
        parts.append(part)
    result = np.zeros_like(mask)
    if not parts:
        return result
    main = max(parts, key=len)
    sharpness = residual[tuple(zip(*main))].mean()
    for part in parts:
        if len(part) < max(12, .08 * len(main)):
            continue
        indices = tuple(zip(*part))
        if len(part) >= len(main) / 3 or residual[indices].mean() >= .85 * sharpness:
            result[indices] = True
    return result


def foreground(image, top, bottom, translucent):
    pixels = np.asarray(image, dtype=np.float32)
    h, w = pixels.shape[:2]
    visible = pixels[:, :, 3] >= 48
    if translucent:
        return visible, {"mask": "alpha"}

    t = np.linspace(0, 1, h)[:, None, None]
    rgb = pixels[:, :, :3]
    delta = np.linalg.norm(rgb - ((1 - t) * top + t * bottom), axis=-1)
    mask = (delta > 32) & visible
    if min(h, w) >= 32:
        edge = np.ones_like(mask)
        band = max(1, min(w, h) // 20)
        edge[band:-band, band:-band] = False
        spread = float(np.percentile(delta[edge], 80))
        if spread < 12 and mask.mean() < .12:
            # On even paper the main subject can be paler than a few strong accents.
            # Require a coherent area clearly above the edge noise before expanding it.
            cutoff = max(12., 2 * np.percentile(delta[edge], 95))
            faint = (delta > cutoff) & visible
            if max(.012, 3 * mask.mean()) < faint.mean() < .85:
                solid = _filter(faint, ImageFilter.MedianFilter(3)) & faint
                if solid.sum() > .8 * faint.sum():
                    return solid, {"mask": "low_contrast"}
        if spread > 20:
            # An illustration may fill the page or contain several panels. If the
            # border model fails for most of both the edge and the full image,
            # there is no reliable distinction between the subject and the paper.
            if mask[edge].mean() > .5 and mask.mean() > .5:
                return visible, {"mask": "ambiguous"}
            # Distractors on a soft backdrop have similar colors but lower local contrast.
            soft = image.filter(ImageFilter.GaussianBlur(1.35))
            residual = np.linalg.norm(rgb - np.asarray(soft, dtype=float)[:, :, :3], axis=-1)
            focus = residual > max(16, 2.25 * np.percentile(residual[edge], 90))
            broad = _filter(focus, ImageFilter.MaxFilter(5))
            smooth = _filter(broad, ImageFilter.MedianFilter(3))
            sharp = _substantial(_filter(smooth, ImageFilter.MinFilter(3)), residual) & visible
            # Ignore weak or pervasive detail and preserve a flat, tight crop.
            if .01 < sharp.mean() < .7 and (mask & sharp).sum() > .25 * sharp.sum():
                return sharp, {"mask": "focus", "variation": round(min(1., spread / 80), 4)}
    return mask, {"mask": "gradient"}


def solidity(mask, widths):
    """Estimate interior fraction at a scale proportional to the projected subject."""
    size = min(a * b for a, b in zip(widths, mask.shape[::-1]))
    if size < 16:
        return None
    radius = min(4, max(1, round(size / 38)))
    inner = _filter(mask, ImageFilter.MinFilter(2 * radius + 1))
    return round(float(inner.sum() / mask.sum()), 4)
