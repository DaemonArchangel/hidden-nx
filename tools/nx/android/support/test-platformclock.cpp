#include "../../../../src/tier0/platformclock_core_nx.h"
#include "../../../../src/tier0/platformcalendar_core_nx.h"
#include <cstring>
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
    // Deterministic UTC calendar tests; local conversion uses a POSIX TZ
    // with a known one-hour offset, independent of the CI runner's locale.
    using namespace hidden_nx_calendar;
    const time_t epoch = 0;
    const time_t beforeEpoch = -1;
    const time_t leapDay = 951782400; // 2000-02-29 00:00:00 UTC
    struct tm calendar = {};
    assert(Convert(&epoch, &calendar, true) == &calendar);
    assert(calendar.tm_year == 70 && calendar.tm_mon == 0 &&
           calendar.tm_mday == 1 && calendar.tm_wday == 4);
    assert(Convert(&beforeEpoch, &calendar, true));
    assert(calendar.tm_year == 69 && calendar.tm_mon == 11 &&
           calendar.tm_mday == 31 && calendar.tm_sec == 59);
    assert(Convert(&leapDay, &calendar, true));
    assert(calendar.tm_year == 100 && calendar.tm_mon == 1 &&
           calendar.tm_mday == 29);
    assert(setenv("TZ", "UTC-1", 1) == 0);
    tzset();
    assert(Convert(&epoch, &calendar, false) && calendar.tm_hour == 1);
    char buffer[27];
    memset(buffer, 'X', sizeof(buffer));
    assert(!LocalTimeString(&epoch, buffer, 25) && buffer[0] == 'X');
    assert(LocalTimeString(&epoch, buffer, 26) == buffer);
    assert(strcmp(buffer, "Thu Jan  1 01:00:00 1970\n") == 0);
    assert(buffer[26] == 'X');
    calendar.tm_year = 10000;
    assert(!Format(calendar, buffer, sizeof(buffer)));
    assert(!Convert(nullptr, &calendar, true));
    assert(!Convert(&epoch, nullptr, true));
    assert(!LocalTimeString(&epoch, nullptr, 26));
    std::vector<std::thread> calendarThreads;
    for (unsigned i = 0; i < 4; ++i)
        calendarThreads.emplace_back([&] {
            for (unsigned j = 0; j < 1000; ++j)
            {
                struct tm local = {};
                char text[26];
                assert(Convert(&leapDay, &local, true));
                assert(local.tm_mday == 29 && local.tm_hour == 0);
                assert(LocalTimeString(&epoch, text, sizeof(text)));
                assert(strcmp(text, "Thu Jan  1 01:00:00 1970\n") == 0);
            }
        });
    for (auto &thread : calendarThreads)
        thread.join();
    std::puts("platform calendar UTC, local time, bounded ctime and concurrency PASS");
    std::puts("platform clock units, benchmark progression, concurrency and main-thread identity PASS");
}
