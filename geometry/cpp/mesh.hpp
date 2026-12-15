#pragma once

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <stdexcept>
#include <vector>

namespace molviz {

// Read a pinned Python buffer without imposing an alignment or aliasing contract.
struct SamplesView {
    const char* data;
    std::size_t size;
    bool single;

    double operator[](std::size_t pos) const {
        if (single) {
            float sample;
            std::memcpy(&sample, data + pos * sizeof(sample), sizeof(sample));
            return sample;
        }
        double value;
        std::memcpy(&value, data + pos * sizeof(value), sizeof(value));
        return value;
    }
};

struct Vec3 {
    double x, y, z;
    Vec3 operator+(Vec3 v) const { return {x + v.x, y + v.y, z + v.z}; }
    Vec3 operator-(Vec3 v) const { return {x - v.x, y - v.y, z - v.z}; }
    Vec3 operator*(double s) const { return {x * s, y * s, z * s}; }
};

using Points = std::vector<Vec3>;
using Quad = std::array<std::uint32_t, 4>;
using Triangle = std::array<std::uint32_t, 3>;
static_assert(sizeof(Vec3) == 24 && sizeof(Quad) == 16 && sizeof(Triangle) == 12);

template<class Face> struct Mesh {
    Points vertices;
    std::vector<Face> faces;
};

inline double dot(Vec3 a, Vec3 b) {
    // Match the compensated sum of the three products in Python 3.12+.
    double sum = a.x * b.x;
    double error = 0.;
    for (double x : {a.y * b.y, a.z * b.z}) {
        const double t = sum + x;
        error += std::abs(sum) >= std::abs(x) ? (sum - t) + x : (x - t) + sum;
        sum = t;
    }
    return sum + error;
}

inline Vec3 cross(Vec3 a, Vec3 b) {
    return {a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x};
}

inline Vec3 point(SamplesView input, std::size_t i) {
    return {input[3 * i], input[3 * i + 1], input[3 * i + 2]};
}

inline void check_points(SamplesView input) {
    if (input.size % 3) throw std::invalid_argument("Expected XYZ triples.");
    for (std::size_t i = 0; i < input.size; ++i)
        if (!std::isfinite(input[i])) throw std::invalid_argument("Expected finite coordinates.");
}

using Index = std::array<int, 3>;
using Triple = std::array<double, 3>;

struct Transform {
    Triple origin, space;
    Index order;
    int stride;
};

Points spline(SamplesView points, int subdivisions);
Mesh<Quad> sweep(SamplesView points, SamplesView profiles, int sides);
Mesh<Triangle> volume(SamplesView grid, Index shape, double level, const Transform& transform);
Mesh<Triangle> envelope(SamplesView points, double spacing, double sigma, double level);

}  // namespace molviz
