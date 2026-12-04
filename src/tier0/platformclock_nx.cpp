// Hidden-owned Android ARM64 platform clock and thread identity.
// Do not export CPU frequency as the frequency of the nanosecond counter.
#if !defined(__ANDROID__) || !defined(__aarch64__)
#error Android ARM64 only
#endif
#include "tier0/platform.h"
#include "tier0/fasttimer.h"
#include "tier0/threadtools.h"
#include "platformclock_core_nx.h"
#include <pthread.h>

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

bool ThreadInMainThread()
{
    return g_mainThread.IsCurrent(ThreadGetCurrentId());
}

void DeclareCurrentThreadIsMainThread()
{
    g_mainThread.Declare(ThreadGetCurrentId());
}
