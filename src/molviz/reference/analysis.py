"""Host-only measurements from a user-selected illustration.

No segmentation network or file from the recipe library is required. All
inference here describes visual appearance and never supplies atom positions.
"""

from dataclasses import dataclass
import hashlib
from io import BytesIO
import math
from pathlib import Path
from statistics import median

MAX_BYTES = 24 * 1024 * 1024
MAX_PIXELS = 32_000_000


def channels(color):
    return tuple(bytes.fromhex(color[1:]))


def color_hex(rgb):
    return "#" + "".join(f"{max(0, min(255, round(v))):02X}" for v in rgb)


def mix(a, b, strength):
    return color_hex(x * (1 - strength) + y * strength for x, y in zip(channels(a), channels(b)))


def brightness(rgb):
    return .2126 * rgb[0] + .7152 * rgb[1] + .0722 * rgb[2]


def paper(color):
    """Keep a light canvas, including when the source illustration is dark."""
    luminance = brightness(channels(color))
    if luminance >= 181:
        return color
    return mix(color, "#FCFCFC", (202 - luminance) / (252 - luminance))


def quantile(sorted_values, p):
    return sorted_values[round(p * (len(sorted_values) - 1))]


@dataclass(frozen=True)
class Reference:
    profile: dict
    thumbnail: bytes

    def read_bytes(self):
        """ModelClient image interface. Only the downsampled PNG is accessible."""
        return self.thumbnail


def _palette(colors, image_module):
    # Quantize just the foreground. Frequent chromatic clusters outrank gray
    # halos from antialiasing and soft shadows near the detected background.
    strip = image_module.new("RGB", (len(colors), 1))
    strip.putdata(colors)
    q = strip.quantize(colors=12, method=image_module.Quantize.MEDIANCUT)
    palette = q.getpalette()
    ranked = []
    for count, index in q.getcolors():
        color = tuple(palette[3 * index : 3 * index + 3])
        chroma = (max(color) - min(color)) / 255
        ranked.append((count ** .7 * (.20 + chroma), color))
    chosen = []
    for _, color in sorted(ranked, reverse=True):
        if all(math.dist(color, p) >= 40 for p in chosen):
            chosen.append(color)
        if len(chosen) == 5:
            break
    return [color_hex(c) for c in chosen]


def _accents(colors, palette, count):
    """Find small saturated color families that median-cut quantization can miss."""
    from colorsys import rgb_to_hsv

    groups = [[] for _ in range(12)]
    for rgb in colors:
        if max(rgb) - min(rgb) < 78:
            continue
        hue, saturation, _ = rgb_to_hsv(*rgb)
        if saturation >= .55:
            groups[round(hue * len(groups)) % len(groups)].append(rgb)
    chosen = [channels(hex_color) for hex_color in palette]
    result = []
    for group in sorted(groups, key=len, reverse=True):
        if not max(6, .001 * count) <= len(group) <= .08 * count:
            continue
        color = tuple(median(c) for c in zip(*group))
        if min(math.dist(color, c) for c in chosen) > 90:
            chosen.append(color)
            result.append(color_hex(color))
            if len(result) == 2:
                break
    return result


def _measure(image, image_module, *, accents=False):
    image.thumbnail((192, 192), image_module.Resampling.LANCZOS)
    w, h = image.size
    pixels = list(image.get_flattened_data())
    band = max(1, min(w, h) // 22)

    def border(samples):
        colors = [p[:3] if p[3] >= 128 else (248, 248, 248) for p in samples]
        return tuple(median(x) for x in zip(*colors))

    top = border(pixels[:band * w])
    bottom = border(pixels[-band * w:])
    translucent = sum(p[3] < 64 for p in pixels) > .05 * len(pixels)
    visible, foreground, left, right = [], [], [], []
    for y in range(h):
        t = y / max(1, h - 1)
        bg = tuple(a * (1 - t) + b * t for a, b in zip(top, bottom))
        for x in range(w):
            r, g, b, alpha = pixels[y * w + x]
            if alpha < 48:
                continue
            pixel = (r, g, b)
            visible.append(pixel)
            if translucent or math.dist(pixel, bg) > 32:
                foreground.append(pixel)
                (left if x < w / 2 else right).append(brightness(pixel))
    if not visible:
        raise ValueError("The reference is fully transparent. Choose a visible illustration.")
    if len(foreground) < max(4, len(visible) * .003):
        # A swatch or tightly cropped photograph is still a usable color reference.
        foreground = visible
        top = bottom = (243, 245, 244)
    levels = sorted(brightness(c) for c in foreground)
    lo, mid, hi = (quantile(levels, p) for p in (.05, .50, .95))
    balance = 0
    if left and right:
        balance = max(-1, min(1, (median(right) - median(left)) / 110))
    profile = dict(
        palette=_palette(foreground, image_module),
        background=color_hex(bottom), background_top=color_hex(top),
        contrast=round((hi - lo) / 255, 4),
        highlight=round(min(1, max(0, (quantile(levels, .99) - mid) / 145)), 4),
        coverage=round(len(foreground) / len(pixels), 4),
        light_balance=round(balance, 4), algorithm="palette_v1",
    )
    if accents:
        profile["accents"] = _accents(foreground, profile["palette"], len(visible))
    return profile


def analyze(path, *, accents=False):
    """Read one bounded raster, account for orientation, strip metadata for transport."""
    try:
        from PIL import Image, ImageOps
    except ModuleNotFoundError as exc:
        raise ValueError("Install the MOLVIZ agent dependencies to analyze a reference.") from exc
    path = Path(path).expanduser()
    if not path.is_file() or not 0 < path.stat().st_size <= MAX_BYTES:
        raise ValueError("Choose a local PNG, JPEG or WebP image up to 24 MiB.")
    with path.open("rb") as handle:
        payload = handle.read(MAX_BYTES + 1)
    if len(payload) > MAX_BYTES:
        raise ValueError("Reference exceeds 24 MiB.")
    try:
        with Image.open(BytesIO(payload), formats=("PNG", "JPEG", "WEBP")) as raw:
            if min(raw.size) < 4 or math.prod(raw.size) > MAX_PIXELS:
                raise ValueError("Reference must be at least 4 × 4 and at most 32 megapixels.")
            if getattr(raw, "is_animated", False):
                raise ValueError("Choose a single still image.")
            image = ImageOps.exif_transpose(raw).convert("RGBA")
    except (Image.DecompressionBombError, OSError, SyntaxError) as exc:
        raise ValueError("Invalid reference. Choose a readable PNG, JPEG or WebP image.") from exc
    image.thumbnail((768, 768), Image.Resampling.LANCZOS)
    image.info.clear()
    thumb = BytesIO()
    image.save(thumb, format="PNG")
    profile = _measure(image, Image, accents=accents)
    profile["sha256"] = hashlib.sha256(payload).hexdigest()
    return Reference(profile, thumb.getvalue())


def difference(target, observed):
    """A small appearance-only distance, separate from the human/VLM score."""
    def delta(a, b):
        return math.dist(channels(a), channels(b)) / (255 * math.sqrt(3))

    foreground = sum(min(delta(c, d) for d in observed["palette"])
                     for c in target["palette"]) / len(target["palette"])
    background = sum(delta(paper(target[k]), observed[k])
                     for k in ("background", "background_top")) / 2
    contrast = abs(target["contrast"] - observed["contrast"])
    highlights = abs(target["highlight"] - observed["highlight"])
    return round(.55 * foreground + .20 * background + .15 * contrast + .10 * highlights, 6)
