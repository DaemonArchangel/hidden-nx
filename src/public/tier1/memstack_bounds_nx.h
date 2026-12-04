// Bounds checks shared by Android ARM64 memory stack and host regression.
#pragma once
#include <stdint.h>
#include <limits.h>

namespace hidden_nx_memstack
{
inline bool ValidAlignment(unsigned alignment)
{
    return alignment >= 4 && (alignment & (alignment - 1)) == 0;
}

inline bool ValidConfiguration(unsigned capacity, unsigned alignment)
{
    return capacity > 0 && capacity <= unsigned(INT_MAX) &&
           ValidAlignment(alignment) && alignment <= capacity;
}

// Check using offsets, before doing pointer arithmetic or clearing memory.
// Zero-size requests retain Source's one-alignment-unit behavior.
inline bool AllocationSize(unsigned requested, unsigned alignment,
                           unsigned remaining, unsigned &rounded)
{
    if (!ValidAlignment(alignment))
        return false;
    const uint64_t amount = requested ? requested : alignment;
    const uint64_t aligned = (amount + alignment - 1) & ~(uint64_t(alignment) - 1);
    if (aligned > remaining)
        return false;
    rounded = static_cast<unsigned>(aligned);
    return true;
}

inline bool ValidMark(unsigned mark, unsigned used, unsigned alignment)
{
    return ValidAlignment(alignment) && mark <= used && (mark & (alignment - 1)) == 0;
}
}
