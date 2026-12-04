#include "../../../../src/tier0/platformclock_core_nx.h"
#include "../../../../src/tier0/meminfo_core_nx.h"
#include "../../../../src/tier0/cpuinfo_core_nx.h"
#define PLATFORM_INTERFACE extern "C"
#include "../../../../src/public/tier0/cpumonitoring.h"
#undef PLATFORM_INTERFACE
#include "../../../../src/public/vtf/vtf_bounds_nx.h"
#include "../../../../src/public/bitmap/resample_bounds_nx.h"
#include "../../../../src/public/bitmap/tga_decode_nx.h"
#include "../../../../src/tier0/processstatus_core_nx.h"
#include "../../../../src/public/tier0/fasttimer_units_nx.h"
#include "../../../../src/tier0/platformcalendar_core_nx.h"
#include "../../../../src/tier0/timestamplog_core_nx.h"
#include "../../../../src/tier0/diagnostic_core_nx.h"
#include "../../../../src/tier0/assertcontext_core_nx.h"
#include "../../../../src/tier0/spewgroups_core_nx.h"
#include "../../../../src/tier0/spewcallback_core_nx.h"
#include "../../../../src/public/tier1/memstack_bounds_nx.h"
#include "../../../../src/tier1/uniqueid_core_nx.h"
#include "../../../../src/public/tier1/contextsort_nx.h"
#include "../../../../src/public/particles/sheet_validate_nx.h"
#include "../../../../src/public/particles/renderlist_core_nx.h"
#include "../../../../src/public/particles/dictionary_lifecycle_nx.h"
#include <algorithm>
#include <array>
#include <cstring>
#include <cassert>
#include <cstdio>
#include <thread>
#include <vector>

static bool FormatTest(char *buffer, size_t capacity, const char *format, ...)
{
    va_list args;
    va_start(args, format);
    const bool result = hidden_nx_timestamplog::FormatMessage(buffer, capacity, format, args);
    va_end(args);
    return result;
}

static bool DiagnosticTest(char *buffer, size_t capacity, const char *format, ...)
{
    va_list args;
    va_start(args, format);
    const bool result = hidden_nx_diagnostic::Format(buffer, capacity, format, args);
    va_end(args);
    return result;
}

int main()
{
    using namespace hidden_nx_clock;
    for (unsigned interval : {0u, 1u, 2000u, 5000u, ~0u}) {
        SetCPUMonitoringInterval(interval);
        for (bool disabledResults : {false, true}) {
            const CPUFrequencyResults frequency = GetCPUFrequencyResults(disabledResults);
            assert(frequency.m_timeStamp == 0.0 && frequency.m_GHz == 0.0f &&
                   frequency.m_percentage == 0.0f && frequency.m_lowestPercentage == 0.0f);
            assert(!(frequency.m_GHz > 0.0f)); // Both HUD consumers hide unavailable data.
        }
    }
    std::puts("CPU frequency unavailable-data ABI and monitoring interval regression PASS");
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
    assert(SleepMilliseconds(0));
    const uint64_t sleepStart = MonotonicNanoseconds();
    assert(SleepMilliseconds(12));
    assert(MonotonicNanoseconds() - sleepStart >= 12000000ULL);
    std::puts("ThreadSleep zero-yield and monotonic elapsed sleep PASS");
    using hidden_nx_process::TraceStatus;
    auto trace = [](const char *s) { return hidden_nx_process::ParseTraceStatus(s, strlen(s)); };
    assert(trace("Name:\tcs_linux\nTracerPid:\t0\n") == TraceStatus::Untraced);
    assert(trace("TracerPid:\t1234\n") == TraceStatus::Traced);
    assert(trace("TracerPid: 000000000000000000000001\n") == TraceStatus::Traced);
    assert(trace("TracerPid: 0\nTracerPid: 1\n") == TraceStatus::Unknown);
    assert(trace("TracerPid: -1\n") == TraceStatus::Unknown);
    assert(trace("TracerPid: 1x\n") == TraceStatus::Unknown);
    assert(trace("TracerPid: 1") == TraceStatus::Unknown);
    assert(trace("NotTracerPid: 1\n") == TraceStatus::Unknown);
    assert(trace("Name: none\n") == TraceStatus::Unknown);
    assert(hidden_nx_process::ParseTraceStatus(nullptr, 0) == TraceStatus::Unknown);
    std::puts("guest process trace status bounded parser PASS");
    {
        hidden_nx_meminfo::Memory memory{};
        auto parse=[&](const char *s){return hidden_nx_meminfo::Parse(s,strlen(s),memory);};
        assert(parse("MemTotal:        3276800 kB\nMemFree: 2097152 kB\nMemAvailable: 2621440 kB\nSwapTotal: 0 kB\n"));
        assert(memory.totalMb==3200&&memory.availableMb==2560);
        assert(parse("MemFree: 2048 kB\nMemTotal: 4096 kB\n"));
        assert(memory.totalMb==4&&memory.availableMb==2);
        assert(parse("MemTotal: 4096 kB\nMemAvailable: 0 kB\n"));
        assert(memory.availableMb==0);
        assert(!parse("MemTotal: 4096 kB\nMemAvailable: 8192 kB\n"));
        assert(!parse("MemTotal: 4096 kB\nMemTotal: 4096 kB\nMemFree: 0 kB\n"));
        assert(!parse("MemTotal: 18446744073709551616 kB\nMemFree: 0 kB\n"));
        assert(!parse("MemTotal: 4096 MB\nMemFree: 0 kB\n"));
        assert(!parse("MemTotal: 4096 kB\nMemFree: 0 kB"));
        assert(!parse("MemTotal: 4096 kB\n"));
        assert(memory.totalMb==4&&memory.availableMb==0);
    }
    std::puts("guest meminfo budget parsing, validation and failure preservation PASS");
    {
        hidden_nx_cpuinfo::CPU cpu{};
        auto parse=[&](const char *s){return hidden_nx_cpuinfo::Parse(s,strlen(s),cpu);};
        assert(parse("processor\t: 0\nmodel name\t: ARMv8 Processor rev 1 (v8l)\nCPU implementer\t: 0x41\nBogoMIPS\t: 38.40\n\nprocessor\t: 1\nmodel name\t: ARMv8 Processor rev 1 (v8l)\nCPU implementer\t: 0x41\n\nprocessor\t: 2\nmodel name\t: ARMv8 Processor rev 1 (v8l)\nCPU implementer\t: 0x41\nHardware\t: Nintendo Switch\n"));
        assert(cpu.cores==3&&cpu.armImplementer&&!strcmp(cpu.model,"ARMv8 Processor rev 1 (v8l)"));
        assert(parse("processor: 0\nprocessor: 2\nprocessor: 4\nprocessor: 6\nprocessor: 8\nprocessor: 10\nmodel name: ARMv8\nCPU implementer: 0x41\n"));
        assert(cpu.cores==6);
        assert(!parse("processor: 0\nprocessor: 0\nmodel name: ARMv8\n"));
        assert(!parse("processor: 256\nmodel name: ARMv8\n"));
        assert(!parse("processor: -1\nmodel name: ARMv8\n"));
        assert(!parse("processor: 0\nmodel name: ARMv8\nmodel name: ARM\n"));
        assert(!parse("processor: 0\nmodel name: ARMv8\nCPU implementer: 0x41\nCPU implementer: 0x42\n"));
        assert(!parse("processor: 0\nmodel name: ARMv8"));
        assert(!parse("model name: ARMv8\n"));
        assert(cpu.cores==6&&cpu.armImplementer);
    }
    std::puts("guest CPU topology parsing, identity and failure preservation PASS");
    using namespace hidden_nx_fasttimer;
    constexpr uint64_t day = 86400ULL * 1000000000ULL;
    static_assert(Microseconds(day) == 86400000000ULL, "one day");
    static_assert(Milliseconds(day*365) == 31536000000ULL, "one year");
    static_assert(FromMicroseconds(UINT64_MAX) == UINT64_MAX, "saturation");
    assert(Microseconds(UINT64_MAX) == UINT64_MAX/1000);
    assert(Milliseconds(UINT64_MAX) == UINT64_MAX/1000000);
    assert(FromMicroseconds(UINT64_MAX/1000) == UINT64_MAX/1000*1000);
    assert(FromMicroseconds(UINT64_MAX/1000+1) == UINT64_MAX);
    for (uint64_t us : {0ULL, 1ULL, 1000ULL, 86400000000ULL, 31536000000000ULL})
        assert(Microseconds(FromMicroseconds(us)) == us);
    std::puts("fasttimer nanosecond conversion long duration and saturation PASS");
    using namespace hidden_nx_vtf;
    uint64_t imageBytes = 0;
    assert(TextureBytes(4,4,1,1,1,4,false,3,0,imageBytes) && imageBytes==84);
    assert(TextureBytes(4,4,1,1,1,8,true,3,0,imageBytes) && imageBytes==24);
    assert(TextureBytes(4,4,1,2,6,16,true,3,1,imageBytes) && imageBytes==576);
    assert(!TextureBytes(65535,65535,65535,65535,6,16,false,16,0,imageBytes));
    assert(!TextureBytes(6,4,1,1,1,8,true,3,0,imageBytes));
    assert(!TextureBytes(4,4,1,0,1,4,false,3,0,imageBytes));
    assert(!TextureBytes(4,4,1,1,1,4,false,3,3,imageBytes));
    assert(!TextureBytes(4,4,1,1,1,4,false,4,0,imageBytes));
    assert(ValidResource(16,16) && !ValidResource(17,16) && !ValidResource(-1,16));
    assert(!ValidResource(INT_MAX,INT_MAX));
    assert(ValidOffset(100,80,80,true) && !ValidOffset(100,80,80,false));
    assert(!ValidOffset(79,80,100,true) && !ValidOffset(UINT64_MAX,80,100,true));
    assert(Range(80,16,96) && !Range(80,17,96) && !Range(UINT64_MAX,2,96));
    std::puts("VTF packed resource bounds, mip chain size and overflow PASS");
    using namespace hidden_nx_resample;
    assert(ImageSize(4096,4096,1,4));
    assert(!ImageSize(4096,4096,2,4));
    assert(!ImageSize(INT_MAX,INT_MAX,INT_MAX,16));
    assert(!ImageSize(0,1,1,4) && !ImageSize(1,-1,1,4));
    assert(KernelSize(384,384,1));
    assert(!KernelSize(4096,4096,1));
    assert(Gamma(2.2f,1) && !Gamma(0,1) && !Gamma(NAN,1) && !Gamma(1,INFINITY));
    std::puts("bitmap resampler scratch and gamma bounds PASS");
    {
        uint8_t tga[25]={0,0,10,0,0,0,0,0,0,0,0,0,2,0,2,0,24,0x30,0x83,1,2,3};
        uint8_t pixels[16]={}; size_t used=0;
        assert(hidden_nx_tga::Decode(tga,22,pixels,16,used)&&used==22);
        for (int i=0;i<16;i+=4) assert(pixels[i]==3&&pixels[i+1]==2&&pixels[i+2]==1&&pixels[i+3]==255);
        assert(!hidden_nx_tga::Decode(tga,21,pixels,16,used));
        tga[18]=0x84; assert(!hidden_nx_tga::Decode(tga,22,pixels,16,used));
        tga[18]=0x83; assert(!hidden_nx_tga::Decode(tga,22,pixels,15,used));
        uint8_t gray[]={0,0,3,0,0,0,0,0,0,0,0,0,2,0,2,0,8,0x10,10,20,30,40};
        assert(hidden_nx_tga::Decode(gray,sizeof(gray),pixels,16,used));
        assert(pixels[0]==40&&pixels[4]==30&&pixels[8]==20&&pixels[12]==10);
        uint8_t pal[]={0,1,1,5,0,2,0,24,0,0,0,0,2,0,1,0,8,0x20,1,2,3,4,5,6,5,6};
        assert(hidden_nx_tga::Decode(pal,sizeof(pal),pixels,8,used));
        assert(pixels[0]==3&&pixels[4]==6);
        pal[25]=7; assert(!hidden_nx_tga::Decode(pal,sizeof(pal),pixels,8,used));
        gray[12]=0; assert(!hidden_nx_tga::Decode(gray,sizeof(gray),pixels,16,used));
    }
    std::puts("TGA bounded RLE, palette index, orientation and truncation PASS");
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
    // Cross-check the actual portable UTC implementation against glibc.
    // Test normalized and deliberately out-of-range fields, independently
    // of the non-UTC timezone configured above.
    unsigned cases = 0;
    for (int year : {-400, -1, 0, 69, 70, 100, 138, 200, 500, 10000})
        for (int month : {-25, -1, 0, 1, 11, 12, 25})
            for (int day : {-40, 0, 1, 28, 29, 31, 60})
                for (int hour : {-49, 0, 23, 48})
                    for (int second : {-61, 0, 60, 121})
                    {
                        struct tm input = {};
                        input.tm_year = year;
                        input.tm_mon = month;
                        input.tm_mday = day;
                        input.tm_hour = hour;
                        input.tm_min = 90;
                        input.tm_sec = second;
                        input.tm_isdst = 1;
                        struct tm expected = input;
                        errno = 0;
                        const time_t reference = timegm(&expected);
                        assert(errno == 0);
                        errno = 0;
                        assert(UTCToEpoch(&input) == reference && errno == 0);
                        assert(input.tm_year == expected.tm_year &&
                               input.tm_mon == expected.tm_mon &&
                               input.tm_mday == expected.tm_mday &&
                               input.tm_hour == expected.tm_hour &&
                               input.tm_min == expected.tm_min &&
                               input.tm_sec == expected.tm_sec &&
                               input.tm_wday == expected.tm_wday &&
                               input.tm_yday == expected.tm_yday &&
                               input.tm_isdst == 0);
                        ++cases;
                    }
    struct tm minusOne = {};
    minusOne.tm_year = 70;
    minusOne.tm_mon = 0;
    minusOne.tm_mday = 1;
    minusOne.tm_sec = -1;
    errno = 0;
    assert(UTCToEpoch(&minusOne) == time_t(-1) && errno == 0);
    assert(minusOne.tm_year == 69 && minusOne.tm_mon == 11 && minusOne.tm_mday == 31);
    for (int extreme : {INT_MIN, INT_MAX})
    {
        struct tm overflow = {};
        overflow.tm_year = extreme;
        overflow.tm_mon = extreme;
        overflow.tm_mday = extreme;
        overflow.tm_hour = extreme;
        overflow.tm_min = extreme;
        overflow.tm_sec = extreme;
        errno = 0;
        assert(UTCToEpoch(&overflow) == time_t(-1) && errno == EOVERFLOW);
        assert(overflow.tm_year == extreme && overflow.tm_mon == extreme);
    }
    errno = 0;
    assert(UTCToEpoch(nullptr) == time_t(-1) && errno == EINVAL);
    std::printf("platform calendar UTC normalization: %u libc comparison cases PASS\n", cases);
    std::puts("platform calendar UTC, local time, bounded ctime and concurrency PASS");
    using hidden_nx_timestamplog::Timeline;
    Timeline timeline;
    auto stamp = timeline.Record(123);
    assert(stamp.elapsedUs == 123 && stamp.deltaUs == 123);
    stamp = timeline.Record(200);
    assert(stamp.elapsedUs == 200 && stamp.deltaUs == 77);
    stamp = timeline.Record(150);
    assert(stamp.elapsedUs == 200 && stamp.deltaUs == 0);
    std::vector<std::thread> logThreads;
    for (unsigned i = 0; i < 4; ++i)
        logThreads.emplace_back([&, i] {
            for (unsigned j = 0; j < 1000; ++j)
            {
                const uint64_t requested = 1000 + i * 1000 + j;
                const auto sample = timeline.Record(requested);
                assert(sample.elapsedUs >= requested);
                assert(sample.deltaUs <= sample.elapsedUs);
            }
        });
    for (auto &thread : logThreads)
        thread.join();
    stamp = timeline.Record(0);
    assert(stamp.elapsedUs == 4999 && stamp.deltaUs == 0);
    char log[16];
    assert(FormatTest(log, sizeof(log), "%s %d\n", "scope", 42));
    assert(strcmp(log, "scope 42 ") == 0);
    assert(FormatTest(log, 5, "%s", "abcdef"));
    assert(strcmp(log, "abcd") == 0);
    assert(!FormatTest(log, 0, "%s", "bad"));
    assert(!FormatTest(log, sizeof(log), nullptr));
    std::puts("timestamp log bounded formatting and concurrent monotonic timeline PASS");
    char diagnostic[32];
    memset(diagnostic, 'X', sizeof(diagnostic));
    assert(DiagnosticTest(diagnostic, sizeof(diagnostic), "%s %d\n%s", "line", 17, "next"));
    assert(strcmp(diagnostic, "line 17\nnext") == 0);
    assert(DiagnosticTest(diagnostic, 5, "%s", "0123456789"));
    assert(strcmp(diagnostic, "0123") == 0);
    assert(diagnostic[5] == '1');
    assert(DiagnosticTest(diagnostic, 1, "%s", "x") && diagnostic[0] == '\0');
    assert(!DiagnosticTest(diagnostic, 0, "%s", "bad"));
    assert(!DiagnosticTest(nullptr, 5, "%s", "bad"));
    assert(!DiagnosticTest(diagnostic, sizeof(diagnostic), nullptr) && diagnostic[0] == '\0');
    assert(DiagnosticTest(diagnostic, sizeof(diagnostic), "%s", "%n literal"));
    assert(strcmp(diagnostic, "%n literal") == 0);
    std::puts("early diagnostic bounded formatting and literal payload PASS");
    hidden_nx_assert::ContextStore contexts;
    contexts.Set({2, "main.cpp", 123});
    std::vector<std::thread> assertThreads;
    for (int i = 0; i < 4; ++i)
        assertThreads.emplace_back([&, i] {
            const auto empty = contexts.Take();
            assert(!empty.file && empty.line == 0);
            for (int j = 0; j < 1000; ++j)
            {
                contexts.Set({2, "worker.cpp", i * 1000 + j});
                std::this_thread::yield();
                const auto current = contexts.Take();
                assert(current.type == 2 && current.line == i * 1000 + j);
                assert(strcmp(current.file, "worker.cpp") == 0);
                assert(!contexts.Take().file);
            }
        });
    for (auto &thread : assertThreads)
        thread.join();
    const auto mainContext = contexts.Take();
    assert(mainContext.type == 2 && mainContext.line == 123 &&
           strcmp(mainContext.file, "main.cpp") == 0);
    assert(!contexts.Take().file);
    using TestCallback = int (*)(int);
    hidden_nx_assert::CallbackSlot<TestCallback> notify;
    assert(!notify.Get());
    const TestCallback increment = +[](int n) { return n + 1; };
    const TestCallback decrement = +[](int n) { return n - 1; };
    notify.Set(increment);
    assert(notify.Get()(5) == 6);
    std::thread change([&] { notify.Set(decrement); });
    change.join();
    assert(notify.Get()(5) == 4);
    notify.Set(nullptr);
    assert(!notify.Get());
    std::puts("assertion context isolation, consumption and callback publication PASS");
    hidden_nx_spew::Groups groups;
    assert(groups.Active("developer", 0));
    assert(!groups.Active("developer", 1));
    assert(groups.Activate("*", 2));
    assert(groups.Active("unknown", 2));
    assert(!groups.Active("unknown", 3));
    char groupName[] = "DeVeLoPeR";
    assert(groups.Activate(groupName, 1));
    memset(groupName, 'X', sizeof(groupName) - 1);
    assert(groups.Active("developer", 1));
    assert(!groups.Active("DEVELOPER", 2));
    assert(groups.Activate("DEVELOPER", 4));
    assert(groups.Active("developer", 4));
    assert(groups.Activate("*", -1));
    assert(!groups.Active("unknown", 0));
    assert(groups.Active("developer", 4));
    assert(!groups.Activate(nullptr, 1));
    assert(!groups.Activate("", 1));
    std::vector<std::thread> spewThreads;
    for (int i = 0; i < 4; ++i)
        spewThreads.emplace_back([&, i] {
            char name[32];
            snprintf(name, sizeof(name), "worker-%d", i);
            for (int j = 0; j < 1000; ++j)
            {
                assert(groups.Activate(name, j));
                assert(groups.Active(name, j));
                assert(!groups.Active(name, j + 1));
                assert(groups.Active("developer", 4));
            }
        });
    for (auto &thread : spewThreads)
        thread.join();
    std::puts("spew group wildcard, case folding, owned names and concurrency PASS");
    struct TestMetadata { const char *group; int level; };
    using TestContext = hidden_nx_spew::CallbackContext<TestMetadata>;
    TestContext callbackContext;
    const TestMetadata outer{"console", 2};
    const TestMetadata nested{"developer", 5};
    assert(!callbackContext.Get());
    {
        TestContext::Scope scope(callbackContext, outer);
        assert(scope.Entered() && callbackContext.Get() == &outer);
        {
            TestContext::Scope recurse(callbackContext, nested);
            assert(!recurse.Entered() && callbackContext.Get() == &outer);
        }
        std::thread other([&] {
            assert(!callbackContext.Get());
            TestContext::Scope scope(callbackContext, nested);
            assert(scope.Entered() && callbackContext.Get() == &nested);
        });
        other.join();
        assert(callbackContext.Get() == &outer);
    }
    assert(!callbackContext.Get());
    std::puts("spew callback context recursion guard, thread isolation and restoration PASS");
    using namespace hidden_nx_memstack;
    assert(ValidConfiguration(1024, 16));
    assert(!ValidConfiguration(0, 16));
    assert(!ValidConfiguration(1024, 0));
    assert(!ValidConfiguration(1024, 12));
    assert(!ValidConfiguration(UINT_MAX, 16));
    assert(!ValidConfiguration(8, 16));
    unsigned rounded = 77;
    assert(AllocationSize(0, 16, 16, rounded) && rounded == 16);
    assert(AllocationSize(17, 16, 32, rounded) && rounded == 32);
    assert(!AllocationSize(17, 16, 31, rounded) && rounded == 32);
    assert(!AllocationSize(UINT_MAX, 16, UINT_MAX, rounded));
    assert(!AllocationSize(1, 0, 64, rounded));
    assert(ValidMark(0, 32, 16));
    assert(ValidMark(32, 32, 16));
    assert(!ValidMark(33, 32, 16));
    assert(!ValidMark(1, 32, 16));
    for (unsigned alignment : {4u, 8u, 16u, 64u, 4096u})
        for (unsigned bytes = 0; bytes < 8192; ++bytes)
        {
            const uint64_t expected = bytes ? ((uint64_t(bytes) + alignment - 1) / alignment) * alignment : alignment;
            assert(AllocationSize(bytes, alignment, 8192, rounded));
            assert(rounded == expected);
            assert(!AllocationSize(bytes, alignment, rounded - 1, rounded));
        }
    std::puts("memory stack allocation overflow, alignment and mark bounds PASS");
    const char guid[] = "00112233-4455-6677-8899-aabbccddeeff";
    const unsigned char guidBytes[16] = {
        0x33,0x22,0x11,0x00,0x55,0x44,0x77,0x66,
        0x88,0x99,0xaa,0xbb,0xcc,0xdd,0xee,0xff
    };
    unsigned char id[16];
    char idText[38];
    assert(hidden_nx_id::Parse(id, guid, sizeof(guid)));
    assert(memcmp(id, guidBytes, 16) == 0);
    assert(hidden_nx_id::Format(id, idText, 37));
    assert(strcmp(idText, guid) == 0);
    assert(hidden_nx_id::Parse(id, "  00112233-4455-6677-8899-AABBCCDDEEFF\r\n", 40));
    assert(memcmp(id, guidBytes, 16) == 0);
    assert(!hidden_nx_id::Parse(id, guid, 35));
    const unsigned char zeroId[16] = {};
    assert(memcmp(id, zeroId, 16) == 0);
    assert(!hidden_nx_id::Parse(id, "00112233-4455-6677-8899-aabbccddeefg", 36));
    assert(!hidden_nx_id::Parse(id, "00112233_4455-6677-8899-aabbccddeeff", 36));
    assert(!hidden_nx_id::Parse(id, nullptr, 36));
    assert(!hidden_nx_id::Format(guidBytes, idText, 36) && !idText[0]);
    hidden_nx_id::Generator generator(UINT64_C(0x123456789abcdef));
    std::vector<std::array<unsigned char,16>> generated(16000);
    std::vector<std::thread> idThreads;
    for (unsigned t = 0; t < 4; ++t)
        idThreads.emplace_back([&,t] {
            for (unsigned i = 0; i < 4000; ++i)
                generator.Next(generated[t * 4000 + i].data());
        });
    for (auto &thread : idThreads)
        thread.join();
    std::sort(generated.begin(), generated.end());
    assert(std::adjacent_find(generated.begin(), generated.end()) == generated.end());
    for (const auto &value : generated)
    {
        assert((value[7] >> 4) == 8 && (value[8] & 0xc0) == 0x80);
        assert(hidden_nx_id::Format(value.data(), idText, 37));
        assert(hidden_nx_id::Parse(id, idText, 37));
        assert(memcmp(id, value.data(), 16) == 0);
    }
    std::puts("DMX GUID byte order, strict text roundtrip and 16000 concurrent IDs PASS");
    struct SortLess
    {
        bool Less(int a, int b, void *ctx)
        {
            return *static_cast<bool *>(ctx) ? a > b : a < b;
        }
    };
    std::vector<std::thread> sortThreads;
    for (unsigned t = 0; t < 4; ++t)
        sortThreads.emplace_back([t] {
            bool descending = (t % 2) != 0;
            SortLess less;
            for (size_t n = 0; n < 512; ++n)
            {
                std::vector<int> values(n);
                for (size_t i = 0; i < n; ++i)
                    values[i] = int((i * 37 + n * 17 + t) % 101) - 50;
                auto expected = values;
                std::sort(expected.begin(), expected.end(), [&](int a, int b) {
                    return less.Less(a, b, &descending);
                });
                hidden_nx_sort::Sort(values.data(), values.size(), less, &descending);
                assert(values == expected);
            }
        });
    for (auto &thread : sortThreads)
        thread.join();
    std::puts("context-local sort 2048 concurrent differential cases PASS");
    struct SheetReader
    {
        std::vector<uint32_t> words;
        size_t pos = 0;
        bool valid = true;
        uint32_t Next() {
            if (pos >= words.size()) { valid = false; return 0; }
            return words[pos++];
        }
        int GetInt() { return static_cast<int32_t>(Next()); }
        float GetFloat() { uint32_t bits = Next(); float value; memcpy(&value, &bits, 4); return value; }
        bool IsValid() const { return valid; }
        void PushFloat(float value) { uint32_t bits; memcpy(&bits, &value, 4); words.push_back(bits); }
    };
    auto makeSheet = [](int version) {
        SheetReader sheet;
        sheet.words = {unsigned(version), 1, 3, 0, 2};
        sheet.PushFloat(0.5f);
        for (int frame = 0; frame < 2; ++frame) {
            sheet.PushFloat(0.25f);
            for (int i = 0; i < (version ? 16 : 4); ++i)
                sheet.PushFloat(float(i) / 16.0f);
        }
        return sheet;
    };
    auto validateSheet = [](SheetReader sheet) {
        return hidden_nx_sheet::Validate(sheet, 64, 1024, 4);
    };
    for (int version : {0, 1}) {
        const auto sheet = makeSheet(version);
        assert(validateSheet(sheet));
        for (size_t n = 0; n < sheet.words.size(); ++n) {
            auto truncated = sheet;
            truncated.words.resize(n);
            assert(!validateSheet(truncated));
        }
        for (uint32_t count : {0u, 1025u, UINT_MAX}) {
            auto bad = sheet; bad.words[4] = count; assert(!validateSheet(bad));
        }
        auto bad = sheet; bad.words[2] = 64; assert(!validateSheet(bad));
        bad = sheet; bad.words[5] = 0; assert(!validateSheet(bad));
        bad = sheet; bad.words[6] = 0x7fc00000u; assert(!validateSheet(bad));
        bad = sheet; bad.words[7] = 0x7f800000u; assert(!validateSheet(bad));
        bad = sheet; bad.words[1] = 2;
        bad.words.insert(bad.words.end(), sheet.words.begin()+2, sheet.words.end());
        assert(!validateSheet(bad));
    }
    std::puts("particle sheet version, fractional time, bounds, truncation and duplicate validation PASS");
    using namespace hidden_nx_renderlist;
    assert(DistanceKey(3,4,0,0)==25);
    assert(DistanceKey(3,4,0,2)==49);
    assert(DistanceKey(3,4,0,-2)==9);
    assert(DistanceKey(0,0,0,2)==0);
    assert(DistanceKey(INFINITY,0,0,0)==0);
    assert(Alpha(1,1,false,0)==255);
    assert(Alpha(0.5f,1,true,0.5f)==64);
    assert(Alpha(2,2,false,1)==255);
    assert(Alpha(-1,1,false,1)==0);
    assert(Alpha(NAN,1,false,1)==0);
    assert(Radius(4,true,0.5f)==2);
    assert(Radius(INFINITY,false,1)==0);
    struct Record { float m_flSortKey; int m_nIndex; };
    Record records[] = {{4,2},{1,1},{4,0},{2,3}};
    std::sort(records,records+4,hidden_nx_renderlist::Less<Record>{});
    assert(records[0].m_nIndex==1 && records[1].m_nIndex==3 &&
           records[2].m_nIndex==0 && records[3].m_nIndex==2);
    std::puts("particle render reference distance, alpha, radius and order PASS");
    struct Definition {
        int *destroyed;
        bool live;
        const Definition *FirstCollection() const { return live ? this : nullptr; }
        ~Definition() { ++*destroyed; }
    };
    int destroyed = 0;
    Definition *ids[] = {new Definition{&destroyed,false}, nullptr};
    Definition *names[] = {nullptr, new Definition{&destroyed,true}, new Definition{&destroyed,false}};
    auto idAt = [&](int i){ return ids[i]; };
    auto nameAt = [&](int i){ return names[i]; };
    using hidden_nx_particle_dictionary::HasLive;
    assert(!HasLive(2,idAt));
    assert(HasLive(3,nameAt));
    assert(destroyed == 0);
    names[1]->live = false;
    assert(!HasLive(3,nameAt));
    hidden_nx_particle_dictionary::Destroy(2,idAt);
    hidden_nx_particle_dictionary::Destroy(3,nameAt);
    assert(destroyed == 3);
    std::puts("particle dictionary live collection guard and disjoint ownership PASS");
    std::puts("platform clock units, benchmark progression, concurrency and main-thread identity PASS");
}
