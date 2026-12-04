// Shared clock core for Android ARM64 and host regression.
#pragma once
#include <stdint.h>
#include <stdlib.h>
#include <time.h>

namespace hidden_nx_clock
{
constexpr uint64_t ticksPerSecond = 1000000000ULL;

inline uint64_t MonotonicNanoseconds()
{
    timespec now = {};
    if (clock_gettime(CLOCK_MONOTONIC, &now) != 0)
        abort();
    return uint64_t(now.tv_sec) * ticksPerSecond + uint64_t(now.tv_nsec);
}

// The pinned Source POSIX implementation advances its synthetic time by
// one 66 Hz tick per call in benchmark mode. Keep elapsed time on its own
// real monotonic timeline. Each game module owns its benchmark state.
class Clock
{
public:
    explicit Clock(uint64_t epoch) : epoch_(epoch) {}
    void SetBenchmark(bool enabled)
    {
        __atomic_store_n(&benchmark_, unsigned(enabled), __ATOMIC_RELEASE);
    }
    bool IsBenchmark() const
    {
        return __atomic_load_n(&benchmark_, __ATOMIC_ACQUIRE) != 0;
    }
    double Seconds()
    {
        if (IsBenchmark())
            return double(NextTick()) / 66.0;
        return double(Elapsed()) / double(ticksPerSecond);
    }
    uint32_t Milliseconds()
    {
        if (IsBenchmark())
        {
            const uint64_t tick = NextTick();
            return uint32_t((tick / 66) * 1000 + (tick % 66) * 1000 / 66);
        }
        return uint32_t(Elapsed() / 1000000);
    }
    uint64_t Microseconds()
    {
        if (IsBenchmark())
        {
            const uint64_t tick = NextTick();
            return (tick / 66) * 1000000 + (tick % 66) * 1000000 / 66;
        }
        return Elapsed() / 1000;
    }
private:
    uint64_t NextTick()
    {
        return __atomic_add_fetch(&benchmarkTicks_, uint64_t(1), __ATOMIC_ACQ_REL);
    }
    uint64_t Elapsed() const
    {
        const uint64_t now = MonotonicNanoseconds();
        return now >= epoch_ ? now - epoch_ : 0;
    }
    const uint64_t epoch_;
    unsigned benchmark_ = 0;
    uint64_t benchmarkTicks_ = 0;
};
}
