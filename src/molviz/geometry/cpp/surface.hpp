#pragma once

#include "mesh.hpp"
#include <functional>

namespace molviz {

struct IndexHash {
    std::size_t operator()(const Index& p) const {
        std::size_t value = 0;
        for (int coordinate : p)
            value ^= static_cast<unsigned>(coordinate) + 0x9e3779b9U + (value << 6) + (value >> 2);
        return value;
    }
};

// Keep only crossing cell origins. Sample the eight corners during triangulation.
Mesh<Triangle> triangulate(const std::vector<Index>& cells, const Transform& transform,
                           double level, const std::function<double(Index)>& sample,
                           std::size_t face_budget = 0);

}  // namespace molviz
