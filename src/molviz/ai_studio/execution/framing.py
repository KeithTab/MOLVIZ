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
