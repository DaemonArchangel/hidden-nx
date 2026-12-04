// Android ARM64 software VProf compatibility. No Intel PMU or VTune
// integration exists on the Horizon wrapper. Do not synthesize samples.
#if !defined(__ANDROID__) || !defined(__aarch64__)
#error Android ARM64 only
#endif
#include "tier0/platform.h"
#include "tier0/l2cache.h"
#include <stdlib.h>
#include <stdio.h>
#include <stdarg.h>
#include "tier0/dbg.h"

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

// The pinned NDK emits this libc++ fatal path in exception-free containers.
// Bind only the exact Android ABI symbol and keep it local to this payload.
// Never return from a failed bounds/allocation contract.
extern "C" __attribute__((visibility("hidden"), noreturn))
void HiddenVProfLibcppAbort(const char *format, ...) asm("_ZNSt6__ndk122__libcpp_verbose_abortEPKcz");

extern "C" void HiddenVProfLibcppAbort(const char *format, ...)
{
    char message[512] = {};
    va_list args;
    va_start(args, format);
    vsnprintf(message, sizeof(message), format, args);
    va_end(args);
    Msg("Hidden ARM64 libc++ fatal: %s\n", message);
    abort();
}
