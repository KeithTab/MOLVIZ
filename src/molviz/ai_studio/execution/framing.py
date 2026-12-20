"""Local camera fitting for a structure or a density contour."""


def fit_distance(points, rotation, lens, aspect, margin=.1):
    """Perspective distance along the chosen camera axis, preserving lens and orientation."""
    import numpy as np

    if not 0 <= margin < .45:
        raise ValueError("Use a camera margin from 0 to 0.45, exclusive of 0.45.")
    local = np.asarray(points, dtype=float).reshape(-1, 3) @ np.asarray(rotation, dtype=float)
    extent = np.maximum(abs(local[:, 0]), aspect * abs(local[:, 1]))
    return float(max(1., np.max(local[:, 2] + (extent + 1.5) * lens / (18 * (1 - 2 * margin)))))


def broadside_pose(points, aspect):
    """Look along the least variant axis and fit the full projected input."""
    import numpy as np

    xyz = np.asarray(points, dtype=np.float64).reshape(-1, 3)
    if len(xyz) < 3:
        return None
    # Estimate axes from an evenly spaced sample. Fit against every point.
    sample = xyz[::max(1, len(xyz) // 50000)]
    sample = sample - sample.mean(axis=0)
    variance, axes = np.linalg.eigh(sample.T @ sample)
    if variance[1] <= 1e-10 * max(1, variance[2]):
        return None
    back = axes[:, 0]
    up = axes[:, 1 if aspect >= 1 else 2]
    # Sign choices make the same axes face the same way on repeated imports.
    if back[np.argmax(abs(back))] < 0:
        back = -back
    if up[np.argmax(abs(up))] < 0:
        up = -up
    basis = np.column_stack((np.cross(up, back), up, back))
    projected = xyz @ basis
    center = (projected.max(axis=0) + projected.min(axis=0)) / 2
    projected -= center
    extent = np.maximum(abs(projected[:, 0]), aspect * abs(projected[:, 1]))
    lens = 70.
    # Leave space for atom radii and surface thickness beyond the input points.
    distance = np.max(projected[:, 2] + extent * lens / (18 * .74))
    return dict(lens=lens, direction=back.tolist(), view=dict(
        up=up.tolist(), target=(basis @ center).tolist(), distance=max(1., float(distance))))


def fit_meshes(objects, rotation, lens, aspect, fill):
    """Fit a generated illustration using the projected extrema of its evaluated vertices."""
    import bpy
    import numpy as np

    if not .3 <= fill <= .98:
        raise ValueError("Choose a frame fill between 0.3 and 0.98.")
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    rot = np.asarray(rotation, dtype=float)
    extent = np.full(4, -np.inf)
    slope = np.array((1, aspect)) * lens / (18 * fill)
    lower, upper = np.inf, -np.inf
    total = 0
    for obj in objects:
        if obj.hide_render or obj.type not in ("MESH", "CURVE", "SURFACE", "META"):
            continue
        source = obj.evaluated_get(deps)
        mesh = source.to_mesh()
        try:
            if not mesh or not mesh.polygons:
                continue
            total += len(mesh.vertices)
            if total > 8_000_000:
                raise ValueError("Reduce mesh detail before fitting the camera.")
            mat = np.asarray(source.matrix_world, dtype=float)
            raw = np.empty(3 * len(mesh.vertices), dtype=np.float32)
            mesh.vertices.foreach_get("co", raw)
            # Evaluate both sides of each frustum inequality independently.
            for chunk in np.array_split(raw.reshape(-1, 3), 1 + len(mesh.vertices) // 120000):
                local = chunk @ (mat[:3, :3].T @ rot) + mat[:3, 3] @ rot
                z = local[:, 2:3]
                xy = local[:, :2] * slope
                extent[:2] = np.maximum(extent[:2], np.max(z + xy, axis=0))
                extent[2:] = np.maximum(extent[2:], np.max(z - xy, axis=0))
                lower, upper = min(lower, float(z.min())), max(upper, float(z.max()))
        finally:
            source.to_mesh_clear()
    if not np.isfinite(extent).all():
        raise ValueError("Draw the subject before fitting the generated geometry.")
    x, y = (extent[:2] - extent[2:]) / (2 * slope)
    z = (lower + upper) / 2
    distance = max(float(np.max((extent[:2] + extent[2:]) * .5)), upper + .15) - z
    return dict(lens=lens, direction=rot[:, 2].tolist(), view=dict(
        target=(rot @ [x, y, z]).tolist(), up=rot[:, 1].tolist(), distance=distance))


def frame_overflow(points, world_to_camera, corners, *, perspective):
    """Identify borders crossed by sampled geometry. Never change the requested pose."""
    import numpy as np

    if not points:
        return []
    matrix = np.asarray(world_to_camera, dtype=float)
    frame = np.asarray(corners, dtype=float)
    local = np.asarray(points, dtype=float) @ matrix[:3, :3].T + matrix[:3, 3]
    local = local[local[:, 2] < -1e-6]
    if not len(local):
        return []
    xy = local[:, :2]
    if perspective:
        xy *= frame[0, 2] / local[:, 2:3]
    lower, upper = frame[:, :2].min(axis=0), frame[:, :2].max(axis=0)
    tolerance = (upper - lower) * .0005
    low = xy.min(axis=0) < lower - tolerance
    high = xy.max(axis=0) > upper + tolerance
    return [edge for edge, hit in zip(("left", "right", "top", "bottom"),
                                      (low[0], high[0], high[1], low[1])) if hit]
