// Timestamped diagnostics shared by the Android implementation and host tests.
#pragma once
#include <stdint.h>
#include <stddef.h>
#include <stdarg.h>
#include <stdio.h>

namespace hidden_nx_timestamplog
{
struct Sample
{
    uint64_t elapsedUs;
    uint64_t deltaUs;
};

// Input is real monotonic microseconds relative to a fixed epoch.
// A concurrent call may arrive out of sample order; never move the
// accepted timestamp backwards or underflow its delta.
class Timeline
{
public:
    Sample Record(uint64_t now)
    {
        uint64_t previous = __atomic_load_n(&last_, __ATOMIC_ACQUIRE);
        for (;;)
        {
            const uint64_t accepted = now < previous ? previous : now;
            if (__atomic_compare_exchange_n(&last_, &previous, accepted, false,
                                            __ATOMIC_ACQ_REL, __ATOMIC_ACQUIRE))
                return {accepted, accepted - previous};
        }
    }
private:
    uint64_t last_ = 0;
};

// A bounded single-line format operation. Return false on malformed
// formatting; callers can report the failure without reading the buffer.
inline bool FormatMessage(char *buffer, size_t capacity, const char *format, va_list args)
{
    if (!buffer || !capacity || !format)
        return false;
    buffer[0] = '\0';
    const int written = vsnprintf(buffer, capacity, format, args);
    buffer[capacity - 1] = '\0';
    if (written < 0)
        return false;
    // Keep every record on one log line even if its source contains CR/LF.
    for (size_t i = 0; buffer[i]; ++i)
        if (buffer[i] == '\r' || buffer[i] == '\n')
            buffer[i] = ' ';
    return true;
}
}
