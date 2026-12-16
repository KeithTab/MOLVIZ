#include "mesh.hpp"
#include <limits>

namespace molviz {
namespace {

Vec3 unit(Vec3 v) {
    const double length = std::sqrt(dot(v, v));
    if (!std::isfinite(length) || length < 1e-9)
        throw std::invalid_argument("Degenerate backbone tangent; inspect coincident coordinates");
    return v * (1. / length);
}

Vec3 initial_axis(Vec3 t) {
    const auto x = std::abs(t.x), y = std::abs(t.y), z = std::abs(t.z);
    if (x <= y && x <= z) return {1, 0, 0};
    return y <= z ? Vec3{0, 1, 0} : Vec3{0, 0, 1};
}

}  // namespace

Points spline(SamplesView points, int subdivisions) {
    check_points(points);
    const std::size_t count = points.size / 3;
    if (!count || subdivisions < 1 || subdivisions > 1024)
        throw std::invalid_argument("Invalid spline dimensions.");
    Points path;
    path.reserve((count - 1) * subdivisions + 1);
    for (std::size_t i = 0; i + 1 < count; ++i) {
        const auto p = point(points, i ? i - 1 : 0);
        const auto a = point(points, i), b = point(points, i + 1);
        const auto q = point(points, std::min(count - 1, i + 2));
        const auto linear = b - p;
        const auto quadratic = p * 2 - a * 5 + b * 4 - q;
        const auto cubic = p * -1 + a * 3 - b * 3 + q;
        for (int j = 0; j < subdivisions; ++j) {
            const double t = static_cast<double>(j) / subdivisions;
            path.push_back((a * 2 + linear * t + quadratic * t * t + cubic * std::pow(t, 3.)) * .5);
        }
    }
    path.push_back(point(points, count - 1));
    return path;
}

Mesh<Quad> sweep(SamplesView points, SamplesView profiles, int sides) {
    check_points(points);
    const std::size_t count = points.size / 3;
    if (count < 2) throw std::invalid_argument("Degenerate backbone tangent; inspect coincident coordinates");
    if (sides < 3 || count > std::numeric_limits<std::uint32_t>::max() / sides ||
        profiles.size != count * sides * 2)
        throw std::invalid_argument("Invalid sweep dimensions.");

    Mesh<Quad> mesh;
    mesh.vertices.reserve(count * sides);
    mesh.faces.reserve((count - 1) * sides);
    Vec3 u{}, previous{};
    for (std::size_t i = 0; i < count; ++i) {
        const auto t = unit(point(points, std::min(count - 1, i + 1)) - point(points, i ? i - 1 : 0));
        if (!i) {
            u = unit(cross(t, initial_axis(t)));
        } else {
            // Transport the section by the smallest rotation between successive tangents.
            const auto k = cross(previous, t);
            const double d = dot(previous, t);
            if (d > -.99999) {
                const auto turn = cross(k, u);
                u = u + turn + cross(k, turn) * (1. / (1. + d));
            }
            u = unit(u - t * dot(u, t));
        }
        previous = t;
        const auto v = cross(t, u);
        const auto origin = point(points, i);
        const auto base = static_cast<std::uint32_t>(i * sides);
        for (int j = 0; j < sides; ++j) {
            const auto offset = (i * sides + j) * 2;
            mesh.vertices.push_back(origin + (u * profiles[offset] + v * profiles[offset + 1]));
            if (i) {
                const auto h = (j + 1) % sides;
                mesh.faces.push_back({base - sides + j, base - sides + h, base + h, base + j});
            }
        }
    }
    return mesh;
}

}  // namespace molviz
