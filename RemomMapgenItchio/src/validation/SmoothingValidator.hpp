#pragma once
// SmoothingValidator — validates terrain smoothing rules for the world map.

#include <vector>
#include <string>
#include "mom_data/MomConstants.hpp"
#include "mom_data/MomWorld.hpp"

namespace mom {

// Validates terrain tiles against smoothing rules (V-009 through V-012).
class SmoothingValidator {
public:
    // Validate a single tile, return violations for that tile.
    static std::vector<SmoothingViolation> validate_tile(
        const MomWorld& world, int plane, int x, int y);

    // Validate all tiles on a plane, return all violations.
    static std::vector<SmoothingViolation> validate_plane(
        const MomWorld& world, int plane);

private:
    // Wrap x coordinate for cylindrical world topology.
    static int wrap_x(int x) {
        return ((x % WORLD_WIDTH) + WORLD_WIDTH) % WORLD_WIDTH;
    }
};

} // namespace mom
