#include "surface.hpp"
#include <limits>
#include <unordered_map>
#include <unordered_set>

namespace molviz {
namespace {

using Field = std::unordered_map<Index, double, IndexHash>;

double sample(const Field& field, const Index& index) {
    const auto it = field.find(index);
    return it == field.end() ? 0. : it->second;
}

std::vector<std::pair<int, double>> weights(double x, double support, double spacing, double sigma) {
    const double low = std::ceil((x - support) / spacing);
    const double high = std::floor((x + support) / spacing);
    // Leave room for all adjacent corners, including offsets at negative indices.
    if (low < std::numeric_limits<int>::min() + 2 || high > std::numeric_limits<int>::max() - 2)
        throw std::invalid_argument("Envelope coordinate exceeds the grid index range.");
    std::vector<std::pair<int, double>> result;
    for (int i = static_cast<int>(low); i <= high; ++i)
        result.emplace_back(i, std::exp(-.5 * std::pow((i * spacing - x) / sigma, 2.)));
    return result;
}

std::vector<Index> crossings(const Field& field, double level) {
    std::unordered_set<Index, IndexHash> starts;
    for (const auto& [point, value] : field) {
        if (value < level) continue;
        for (int axis = 0; axis < 3; ++axis) {
            for (int sign : {-1, 1}) {
                auto adjacent = point;
                adjacent[axis] += sign;
                if (sample(field, adjacent) >= level) continue;
                // Four cells share this crossing edge.
                for (int i = 0; i < 4; ++i) {
                    auto start = point;
                    start[axis] += std::min(sign, 0);
                    start[(axis + 1) % 3] -= i & 1;
                    start[(axis + 2) % 3] -= i >> 1;
                    starts.insert(start);
                }
            }
        }
        if (starts.size() > 65'000)
            throw std::invalid_argument("Envelope has too many crossings. Increase spacing or select fewer residues.");
    }
    // Preserve the reference implementation's lexicographic ZYX traversal.
    std::vector<Index> sorted(starts.begin(), starts.end());
    std::sort(sorted.begin(), sorted.end());
    return sorted;
}

}  // namespace

Mesh<Triangle> envelope(SamplesView points, double spacing, double sigma, double level) {
    check_points(points);
    const double support = 3.5 * sigma;
    if (!(spacing > 0 && sigma > 0 && level > 0) || !std::isfinite(support) ||
        !std::isfinite(spacing) || !std::isfinite(level))
        throw std::invalid_argument("Expected finite positive envelope settings.");
    const auto samples = std::ceil(2 * support / spacing) + 1;
    if (points.size / 3 * samples * samples * samples > 18'000'000)
        throw std::invalid_argument("Envelope exceeds the sampling budget. Increase spacing or narrow the selection.");

    Field field;
    for (std::size_t i = 0; i < points.size; i += 3) {
        const auto xs = weights(points[i], support, spacing, sigma);
        const auto ys = weights(points[i + 1], support, spacing, sigma);
        const auto zs = weights(points[i + 2], support, spacing, sigma);
        for (auto [z, wz] : zs) {
            for (auto [y, wy] : ys) {
                const auto w = wz * wy;
                for (auto [x, wx] : xs) field[{z, y, x}] += w * wx;
                if (field.size() > 800'000)
                    throw std::invalid_argument("Envelope grid is too large. Increase spacing or select fewer residues.");
            }
        }
    }
    const Transform transform{{0, 0, 0}, {spacing, spacing, spacing}, {0, 1, 2}, 1};
    return triangulate(crossings(field, level), transform, level,
                       [&](Index index) { return sample(field, index); }, 380'000);
}

}  // namespace molviz
