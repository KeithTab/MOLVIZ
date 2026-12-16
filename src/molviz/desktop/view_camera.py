"""Perspective camera in the centered coordinate system used by the compiler."""

import math

import numpy as np


def normalized(v):
    return v / np.linalg.norm(v)


def axis_rotation(axis, angle):
    x, y, z = axis
    cross = np.array(((0, -z, y), (z, 0, -x), (-y, x, 0)))
    return np.eye(3) + math.sin(angle) * cross + (1 - math.cos(angle)) * (cross @ cross)


class Camera:
    def __init__(self, spec, points, aspect):
        self.lens = spec["lens"]
        self.aspect = aspect
        back = normalized(np.array(spec["direction"], dtype=float))
        view = spec.get("view")
        up = np.array(view["up"] if view else (0, 0, 1), dtype=float)
        if np.linalg.norm(np.cross(up, back)) < 1e-8:
            up = np.array([0.0, 1.0, 0.0])
        right = normalized(np.cross(up, back))
        self.axes = np.column_stack((right, np.cross(back, right), back))
        if view:
            self.target = np.array(view["target"], dtype=float)
            self.distance = view["distance"]
        else:
            self.roll(math.radians(spec.get("roll", 0)))
            local = points @ self.axes
            center = (local.max(axis=0) + local.min(axis=0)) / 2
            self.target = self.axes @ center
            local -= center
            margin = spec.get("headroom", 0)
            tan_y = 18 / (self.lens * aspect)
            height = abs(local[:, 1] * aspect - margin * local[:, 2] * 18 / self.lens)
            extent = np.maximum(abs(local[:, 0]), height / (1 - margin))
            self.distance = max(
                1.0,
                float(
                    np.max(local[:, 2] + extent * self.lens / (18 * spec["framing"]))
                ),
            )
            self.target += self.axes[:, 1] * (margin * self.distance * tan_y)

    @property
    def eye(self):
        return self.target + self.distance * self.axes[:, 2]

    def roll(self, angle):
        self.axes = self.axes @ axis_rotation((0, 0, 1), angle)

    def pan(self, dx, dy, width):
        scale = 36 * self.distance / (self.lens * width)
        self.target += scale * (-dx * self.axes[:, 0] + dy * self.axes[:, 1])

    def project(self, points):
        """Normalized image coordinates, origin at upper left, and forward depth."""
        local = (np.asarray(points) - self.eye) @ self.axes
        depth = -local[:, 2]
        xy = local[:, :2] * [self.lens / 36, -self.aspect * self.lens / 36]
        return 0.5 + xy / depth[:, None], depth

    def pose(self):
        return dict(
            lens=self.lens,
            direction=np.clip(self.axes[:, 2], -1, 1).tolist(),
            view=dict(
                up=np.clip(self.axes[:, 1], -1, 1).tolist(),
                target=self.target.tolist(),
                distance=self.distance,
            ),
        )

    def apply(self, recipe):
        recipe["camera"].pop("roll", None)
        recipe["camera"].update(self.pose())
        recipe["constraints"]["no_clipping"] = False
