// Android ARM64 contention implementation for Hidden-owned mutexes.
// The reference engine's exported Lock(uint32, unsigned) operates on a
// different owner field layout. Do not forward a Hidden mutex to it.
#if !defined(__ANDROID__) || !defined(__aarch64__)
#error This translation unit is for Android ARM64 only.
#endif

#include "tier0/threadtools.h"
#include <sched.h>
#include <time.h>
#include <errno.h>

static_assert(sizeof(ThreadId_t) == 8, "Hidden's mutex owner must remain 64-bit");

namespace
{
void SleepForContention(unsigned milliseconds)
{
    if (!milliseconds)
    {
        sched_yield();
        return;
    }
    timespec remaining = {};
    remaining.tv_sec = milliseconds / 1000U;
    remaining.tv_nsec = (milliseconds % 1000U) * 1000000L;
    timespec interrupted = {};
    while (nanosleep(&remaining, &interrupted) == -1 && errno == EINTR)
        remaining = interrupted;
}
}

void CThreadFastMutex::Lock(const ThreadId_t threadId, unsigned nSpinSleepTime) volatile
{
    // Match the existing fast-mutex policy: optimistic spin, yield during
    // contention, then honor the requested sleep. TT_INFINITE means spin only.
    if (nSpinSleepTime != TT_INFINITE)
    {
        constexpr unsigned spinCount = 8U * 1024U;
        for (unsigned i = spinCount; i; --i)
        {
            if (TryLock(threadId))
                return;
            ThreadPause();
        }
        for (unsigned i = spinCount; i; --i)
        {
            if (TryLock(threadId))
                return;
            ThreadPause();
            if (i % 1024U == 0)
                SleepForContention(0);
        }
        if (nSpinSleepTime)
        {
            for (unsigned i = spinCount; i; --i)
            {
                if (TryLock(threadId))
                    return;
                ThreadPause();
                SleepForContention(0);
            }
        }
        while (!TryLock(threadId))
        {
            ThreadPause();
            SleepForContention(nSpinSleepTime);
        }
    }
    else
    {
        while (!TryLock(threadId))
            ThreadPause();
    }
}
