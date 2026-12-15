#include "surface.hpp"
#include <unordered_map>

namespace molviz {
namespace {

constexpr int tetrahedra[6][4] = {
    {0, 1, 3, 7}, {0, 3, 2, 7}, {0, 2, 6, 7},
    {0, 6, 4, 7}, {0, 4, 5, 7}, {0, 5, 1, 7},
};

struct Edge {
    Index a, b;
    bool operator==(const Edge& other) const { return a == other.a && b == other.b; }
};

struct EdgeHash {
    std::size_t operator()(const Edge& edge) const {
        return IndexHash{}(edge.a) * 31 + IndexHash{}(edge.b);
    }
};

Vec3 position(Index index, const Transform& transform) {
    auto xyz = transform.origin;
    for (int i = 0; i < 3; ++i) {
        const int axis = transform.order[i];
        xyz[axis] += double(index[2 - i]) * transform.stride * transform.space[axis];
    }
    return {xyz[0], xyz[1], xyz[2]};
}

}  // namespace

Mesh<Triangle> triangulate(const std::vector<Index>& cells, const Transform& transform,
                           double level, const std::function<double(Index)>& sample,
                           std::size_t face_budget) {
    Mesh<Triangle> mesh;
    std::unordered_map<Edge, std::uint32_t, EdgeHash> edges;
    edges.reserve(cells.size() * 3);
    for (const auto& cell : cells) {
        Index indices[8];
        Vec3 coords[8];
        double values[8];
        for (int i = 0; i < 8; ++i) {
            indices[i] = {cell[0] + (i >> 2), cell[1] + ((i >> 1) & 1), cell[2] + (i & 1)};
            coords[i] = position(indices[i], transform);
            values[i] = sample(indices[i]);
        }
        auto vertex = [&](int i, int j) {
            Edge key{indices[i], indices[j]};
            // All edges meeting a corner exactly on the level share that vertex.
            if (values[i] == level) key.b = key.a;
            else if (values[j] == level) key.a = key.b;
            else if (key.b < key.a) std::swap(key.a, key.b);
            const auto [it, inserted] = edges.try_emplace(key, mesh.vertices.size());
            if (inserted) {
                const double t = (level - values[i]) / (values[j] - values[i]);
                mesh.vertices.push_back(coords[i] + (coords[j] - coords[i]) * t);
            }
            return it->second;
        };

        for (const auto& tet : tetrahedra) {
            int upper[4], lower[4], hi = 0, lo = 0;
            for (int i : tet) {
                if (values[i] >= level) upper[hi++] = i;
                else lower[lo++] = i;
            }
            if (!hi || !lo) continue;
            std::uint32_t poly[4];
            if (hi == 2) {
                poly[0] = vertex(upper[0], lower[0]);
                poly[1] = vertex(upper[0], lower[1]);
                poly[2] = vertex(upper[1], lower[1]);
                poly[3] = vertex(upper[1], lower[0]);
            } else {
                const auto one = hi == 1 ? upper[0] : lower[0];
                const auto* three = hi == 1 ? lower : upper;
                for (int j = 0; j < 3; ++j) poly[j] = vertex(one, three[j]);
            }
            const auto outward = coords[lower[0]] - coords[upper[0]];
            for (int j = 1; j <= (hi == 2 ? 2 : 1); ++j) {
                const auto a = poly[0], b = poly[j], c = poly[j + 1];
                const auto n = cross(mesh.vertices[b] - mesh.vertices[a], mesh.vertices[c] - mesh.vertices[a]);
                if (dot(n, n) > 1e-20) {
                    if (face_budget && mesh.faces.size() >= face_budget)
                        throw std::invalid_argument("Envelope is too detailed. Increase spacing or narrow the selection.");
                    mesh.faces.push_back(dot(n, outward) > 0 ? Triangle{a, b, c} : Triangle{a, c, b});
                }
            }
        }
    }
    return mesh;
}

Mesh<Triangle> volume(SamplesView grid, Index shape, double level, const Transform& transform) {
    auto axes = transform.order;
    std::sort(axes.begin(), axes.end());
    if (axes != Index{0, 1, 2} || transform.stride < 1 || !std::isfinite(level))
        throw std::invalid_argument("Invalid volume transform or isovalue.");
    std::size_t size = 1;
    for (int n : shape) {
        if (n < 2 || size > (256U * 256 * 256) / n)
            throw std::invalid_argument("Invalid sampled volume dimensions.");
        size *= n;
    }
    if (grid.size != size) throw std::invalid_argument("Volume buffer does not match its shape.");

    // Check the crossing budget before allocating any vertices or faces.
    const auto [nz, ny, nx] = shape;
    const int plane = nx * ny;
    const int offsets[] = {0, 1, nx, nx + 1, plane, plane + 1, plane + nx, plane + nx + 1};
    std::vector<Index> cells;
    for (int z = 0; z < nz - 1; ++z) {
        for (int y = 0; y < ny - 1; ++y) {
            for (int x = 0; x < nx - 1; ++x) {
                const int start = z * plane + y * nx + x;
                const bool first = grid[start] >= level;
                int k = 1;
                while (k < 8 && (grid[start + offsets[k]] >= level) == first) ++k;
                if (k == 8) continue;
                if (cells.size() == 1'000'000)
                    throw std::invalid_argument("The contour exceeds the mesh budget. Increase data.stride or change the isovalue.");
                cells.push_back({z, y, x});
            }
        }
    }
    return triangulate(cells, transform, level, [&](Index index) {
        return grid[index[0] * plane + index[1] * nx + index[2]];
    });
}

}  // namespace molviz
