// Hidden-owned Android ARM64 platform clock and thread identity.
// Do not export CPU frequency as the frequency of the nanosecond counter.
#if !defined(__ANDROID__) || !defined(__aarch64__)
#error Android ARM64 only
#endif
#include "tier0/platform.h"
#include "tier0/fasttimer.h"
#include "tier0/threadtools.h"
#include "platformclock_core_nx.h"
#include "platformcalendar_core_nx.h"
#include <stddef.h>
#include <pthread.h>
#include <fcntl.h>
#include <unistd.h>
#include "processstatus_core_nx.h"
#include "meminfo_core_nx.h"
#include "cpuinfo_core_nx.h"

static_assert(sizeof(ThreadId_t) == sizeof(pthread_t), "wrapper thread handle ABI");

// Constant initialization makes conversion factors available even during
// constructors in other translation units. Plat_Rdtsc's pinned ARM64
// compatibility overlay samples monotonic nanoseconds, not physical CPU cycles.
uint64 g_ClockSpeed = hidden_nx_clock::ticksPerSecond;
double g_ClockSpeedMicrosecondsMultiplier = 1.0e-3;
double g_ClockSpeedMillisecondsMultiplier = 1.0e-6;
double g_ClockSpeedSecondsMultiplier = 1.0e-9;

namespace
{
hidden_nx_clock::MainThreadIdentity g_mainThread;
// Initialize on first use: callers during global construction are safe.
hidden_nx_clock::Clock &ModuleClock()
{
    static hidden_nx_clock::Clock clock(hidden_nx_clock::MonotonicNanoseconds());
    return clock;
}
}

double Plat_FloatTime() { return ModuleClock().Seconds(); }
uint32 Plat_MSTime() { return ModuleClock().Milliseconds(); }
uint64 Plat_USTime() { return ModuleClock().Microseconds(); }
bool Plat_IsInBenchmarkMode() { return ModuleClock().IsBenchmark(); }
void Plat_SetBenchmarkMode(bool enabled) { ModuleClock().SetBenchmark(enabled); }

ThreadId_t ThreadGetCurrentId()
{
    // Match the pinned donor POSIX definition and keep the full width.
    return static_cast<ThreadId_t>(pthread_self());
}

void ThreadSleep(unsigned duration)
{
    if (!hidden_nx_clock::SleepMilliseconds(duration))
        abort();
}

bool ThreadInMainThread()
{
    return g_mainThread.IsCurrent(ThreadGetCurrentId());
}

void DeclareCurrentThreadIsMainThread()
{
    g_mainThread.Declare(ThreadGetCurrentId());
}

// Pinned css_nx imports map these two reentrant functions to newlib.
// Verify the standard fields of the Android-facing calendar ABI.
static_assert(sizeof(time_t) == 8, "ARM64 calendar requires 64-bit time_t");
static_assert(offsetof(struct tm, tm_sec) == 0 &&
              offsetof(struct tm, tm_min) == 4 &&
              offsetof(struct tm, tm_hour) == 8 &&
              offsetof(struct tm, tm_mday) == 12 &&
              offsetof(struct tm, tm_mon) == 16 &&
              offsetof(struct tm, tm_year) == 20 &&
              offsetof(struct tm, tm_wday) == 24 &&
              offsetof(struct tm, tm_yday) == 28 &&
              offsetof(struct tm, tm_isdst) == 32,
              "standard calendar field layout");

struct tm *Plat_localtime(const time_t *value, struct tm *result)
{
    return hidden_nx_calendar::Convert(value, result, false);
}
struct tm *Plat_gmtime(const time_t *value, struct tm *result)
{
    return hidden_nx_calendar::Convert(value, result, true);
}
char *Plat_ctime(const time_t *value, char *buffer, size_t capacity)
{
    return hidden_nx_calendar::LocalTimeString(value, buffer, capacity);
}

time_t Plat_timegm(struct tm *value)
{
    return hidden_nx_calendar::UTCToEpoch(value);
}

// The pinned wrapper stages synthetic Linux /proc/self/status with TracerPid=0.
// This reports guest-visible status only; unknown status never triggers a trap.
bool Plat_IsInDebugSession()
{
    char data[4096];
    int fd = open("/proc/self/status", O_RDONLY);
    if (fd < 0)
        return false;
    size_t used = 0;
    bool valid = true;
    while (used < sizeof(data))
    {
        const ssize_t count = read(fd, data + used, sizeof(data) - used);
        if (count < 0)
        {
            if (errno == EINTR) continue;
            valid = false;
            break;
        }
        if (!count) break;
        used += static_cast<size_t>(count);
    }
    close(fd);
    return valid && hidden_nx_process::ParseTraceStatus(data, used) ==
        hidden_nx_process::TraceStatus::Traced;
}

void Plat_ExitProcess(int code)
{
    // Source's POSIX contract terminates the process with the supplied status.
    // The pinned Horizon wrapper maps _exit to newlib exit (cleanup may run).
    _exit(code);
}

// The wrapper publishes a synthetic Linux memory budget. Report that guest
// contract, not measured physical memory or the process's native heap usage.
// There is no virtual-address-space budget in /proc/meminfo; zero denotes
// unavailable, rather than mislabeling SwapTotal as virtual memory.
bool GetMemoryInformation(MemoryInformation *out)
{
    if (!out||out->m_nStructVersion!=MEMORY_INFORMATION_VERSION)
        return false;
    char data[8192];
    const int fd=open("/proc/meminfo",O_RDONLY);
    if (fd<0) return false;
    size_t used=0;
    bool complete=false;
    while (used<sizeof(data)) {
        const ssize_t count=read(fd,data+used,sizeof(data)-used);
        if (count<0) {
            if (errno==EINTR) continue;
            break;
        }
        if (!count) { complete=true; break; }
        used+=static_cast<size_t>(count);
    }
    close(fd);
    hidden_nx_meminfo::Memory info{};
    if (!complete||!hidden_nx_meminfo::Parse(data,used,info))
        return false;
    MemoryInformation result;
    result.m_nPhysicalRamMbTotal=info.totalMb;
    result.m_nPhysicalRamMbAvailable=info.availableMb;
    *out=result;
    return true;
}

// Immutable per-module guest CPU description. The pinned wrapper stages
// /proc/cpuinfo before guest startup and advertises non-SMT ARM cores.
// No live CPU frequency is available from this ABI (m_Speed remains 0).
namespace
{
struct GuestCPUInfo
{
    CPUInformation info;
    char vendor[16];
    char brand[96];
    GuestCPUInfo()
    {
        char data[8192];
        size_t used=0;
        bool complete=false;
        const int fd=open("/proc/cpuinfo",O_RDONLY);
        if(fd>=0) {
            while(used<sizeof(data)) {
                const ssize_t count=read(fd,data+used,sizeof(data)-used);
                if(count<0) {
                    if(errno==EINTR) continue;
                    break;
                }
                if(!count) { complete=true; break; }
                used+=static_cast<size_t>(count);
            }
            close(fd);
        }
        hidden_nx_cpuinfo::CPU cpu{};
        const bool valid=complete&&hidden_nx_cpuinfo::Parse(data,used,cpu);
        const char *v=valid&&cpu.armImplementer?"ARM":"ARM64";
        const char *b=valid?cpu.model:"ARM64 (guest topology unavailable)";
        size_t i=0;
        for(;v[i]&&i+1<sizeof(vendor);++i) vendor[i]=v[i];
        vendor[i]=0;
        i=0;
        for(;b[i]&&i+1<sizeof(brand);++i) brand[i]=b[i];
        brand[i]=0;
        info.m_Size=sizeof(info);
        info.m_nLogicalProcessors=valid?cpu.cores:1;
        // The supported Tegra guest topology has one hardware thread per core.
        info.m_nPhysicalProcessors=info.m_nLogicalProcessors;
        info.m_szProcessorID=vendor;
        info.m_szProcessorBrand=brand;
        // All x86 CPUID, RDTSC and ISA feature flags remain false.
        // ARM64 SIMD is selected by the compile-time compatibility overlay.
    }
};
}
const CPUInformation *GetCPUInformation()
{
    static GuestCPUInfo cpu;
    return &cpu.info;
}
