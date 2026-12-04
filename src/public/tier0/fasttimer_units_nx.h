// Android ARM64 fast timer samples monotonic nanoseconds, never CPU cycles.
#pragma once
#include <stdint.h>
namespace hidden_nx_fasttimer
{
constexpr uint64_t Microseconds(uint64_t ticks) { return ticks / 1000ULL; }
constexpr uint64_t Milliseconds(uint64_t ticks) { return ticks / 1000000ULL; }
constexpr uint64_t FromMicroseconds(uint64_t us)
{
    // Saturate durations outside the nanosecond representation.
    return us > UINT64_MAX / 1000ULL ? UINT64_MAX : us * 1000ULL;
}
}
