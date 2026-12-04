// Android ARM64 software VProf compatibility. No Intel PMU or VTune
// integration exists on the Horizon wrapper. Do not synthesize samples.
#if !defined(__ANDROID__) || !defined(__aarch64__)
#error Android ARM64 only
#endif
#include "tier0/platform.h"
#include "tier0/l2cache.h"
#include <stdlib.h>

CL2Cache::CL2Cache()
    : m_nID(-1), m_pL2CacheEvent(nullptr), m_i64Start(0),
      m_i64End(0), m_iL2CacheMissCount(0)
{
}
CL2Cache::~CL2Cache() = default;

// UsePME is gated off for Android. An actual attempt to sample through
// this unsupported interface indicates a caller bypassed the guard.
void CL2Cache::Start() { abort(); }
void CL2Cache::End() { abort(); }

// Match the pinned donor POSIX API: VTune unavailable, return failure.
bool vtune(bool) { return false; }
