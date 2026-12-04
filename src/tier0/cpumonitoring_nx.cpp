// Optional CPU-frequency telemetry for the Android ARM64 guest.
// No native frequency or throttling measurement is exposed by the pinned wrapper.
#if defined(__ANDROID__) && defined(__aarch64__)
#include "tier0/platform.h"
#include "tier0/cpumonitoring.h"
#elif defined(HIDDEN_NX_CPU_MONITORING_HOST_TEST)
#define PLATFORM_INTERFACE extern "C"
#include "../public/tier0/cpumonitoring.h"
#undef PLATFORM_INTERFACE
#else
#error Android ARM64 only (except explicit host regression)
#endif
#include <stddef.h>

static_assert(sizeof(CPUFrequencyResults) == 24 &&
              offsetof(CPUFrequencyResults, m_timeStamp) == 0 &&
              offsetof(CPUFrequencyResults, m_GHz) == 8 &&
              offsetof(CPUFrequencyResults, m_percentage) == 12 &&
              offsetof(CPUFrequencyResults, m_lowestPercentage) == 16,
              "CPUFrequencyResults ARM64 ABI");

CPUFrequencyResults GetCPUFrequencyResults(bool)
{
    // Both Hidden HUD consumers require positive GHz and a fresh timestamp.
    // Zero means unavailable; do not report a fabricated speed or percentage.
    return CPUFrequencyResults{};
}

void SetCPUMonitoringInterval(unsigned)
{
    // Monitoring remains unavailable, regardless of requested interval.
    // Do not create a worker or poll a synthetic /proc/cpuinfo.
}
