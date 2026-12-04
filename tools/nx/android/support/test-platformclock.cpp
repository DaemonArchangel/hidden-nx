#include "../../../../src/tier0/platformclock_core_nx.h"
#include <cassert>
#include <cstdio>
#include <thread>
#include <vector>

int main()
{
    using namespace hidden_nx_clock;
    // Synthetic epoch permits deterministic checking of units without sleeps.
    const uint64_t now = MonotonicNanoseconds();
    uint64_t previous = now;
    for (unsigned i = 0; i < 10000; ++i)
    {
        const uint64_t tick = MonotonicNanoseconds();
        assert(tick >= previous);
        previous = tick;
    }
    assert(now > 3000000000ULL);
    Clock real(now - 2000000000ULL);
    assert(real.Seconds() >= 2.0);
    assert(real.Milliseconds() >= 2000);
    const uint64_t a = real.Microseconds();
    assert(a >= 2000000);
    assert(real.Microseconds() >= a);
    Clock benchmark(now);
    assert(!benchmark.IsBenchmark());
    benchmark.SetBenchmark(true);
    assert(benchmark.IsBenchmark());
    assert(benchmark.Seconds() == 1.0 / 66.0);
    assert(benchmark.Milliseconds() == 30);
    assert(benchmark.Microseconds() == 45454);
    for (unsigned i = 3; i < 65; ++i)
        (void)benchmark.Microseconds();
    assert(benchmark.Microseconds() == 1000000);
    std::vector<std::thread> threads;
    for (unsigned i = 0; i < 4; ++i)
        threads.emplace_back([&] {
            for (unsigned j = 0; j < 6600; ++j)
                (void)benchmark.Microseconds();
        });
    for (auto &thread : threads)
        thread.join();
    assert(benchmark.Milliseconds() == 401015);
    benchmark.SetBenchmark(false);
    assert(!benchmark.IsBenchmark());
    assert(benchmark.Seconds() >= 0.0);
    benchmark.SetBenchmark(true);
    assert(benchmark.Microseconds() == 401030303);
    // Exercise full-width owner identity and acquire/release visibility.
    MainThreadIdentity owner;
    constexpr uint64_t mainId = 0x1234567800000001ULL;
    constexpr uint64_t otherId = 0x8765432100000001ULL;
    assert(!owner.IsCurrent(0));
    assert(!owner.IsCurrent(mainId));
    owner.Declare(mainId);
    assert(owner.IsCurrent(mainId));
    assert(!owner.IsCurrent(otherId)); // same low 32 bits
    std::thread worker([&] {
        assert(owner.IsCurrent(mainId));
        assert(!owner.IsCurrent(otherId));
        owner.Declare(otherId);
        assert(owner.IsCurrent(otherId));
    });
    worker.join();
    assert(!owner.IsCurrent(mainId));
    assert(owner.IsCurrent(otherId));
    owner.Declare(mainId);
    assert(owner.IsCurrent(mainId));
    std::puts("platform clock units, benchmark progression, concurrency and main-thread identity PASS");
}
