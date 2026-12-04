// Android ARM64 implementation for Hidden's own reader/writer spin lock.
// The donor engine's newer spin lock has a different internal layout.
#if !defined(__ANDROID__) || !defined(__aarch64__)
#error Android ARM64 only
#endif

#include "tier0/threadtools.h"
#include <sched.h>
#include <time.h>
#include <stdlib.h>

static_assert(sizeof(CThreadSpinRWLock) == 16, "Hidden spin lock layout changed");
static_assert(alignof(CThreadSpinRWLock) == 8, "Hidden spin lock alignment changed");

namespace
{
// Keep short contention cheap; avoid busy-spinning indefinitely on Tegra X1.
void ContentionBackoff(unsigned &attempt)
{
    ThreadPause();
    if (attempt < 8192)
    {
        ++attempt;
        if ((attempt & 63U) == 0)
            sched_yield();
    }
    else
    {
        const timespec delay = {0, 1000000L};
        nanosleep(&delay, nullptr);
    }
}
}

void CThreadSpinRWLock::SpinLockForWrite(const uint32 threadId)
{
    // LockForWrite already incremented the pending writer count.
    unsigned attempt = 0;
    while (!TryLockForWrite(threadId))
        ContentionBackoff(attempt);
}

void CThreadSpinRWLock::LockForRead()
{
    unsigned attempt = 0;
    while (!TryLockForRead())
        ContentionBackoff(attempt);
}

void CThreadSpinRWLock::UnlockRead()
{
    unsigned attempt = 0;
    for (;;)
    {
        const LockInfo_t observed = LoadLockInfo();
        if (observed.m_writerId != 0 || observed.m_nReaders <= 0)
            abort();
        const LockInfo_t desired = {0, observed.m_nReaders - 1};
        if (AssignIf(desired, observed))
            return;
        ContentionBackoff(attempt);
    }
}

void CThreadSpinRWLock::UnlockWrite()
{
    const uint32 threadId = static_cast<uint32>(ThreadGetCurrentId());
    const LockInfo_t observed = LoadLockInfo();
    if (observed.m_writerId != (threadId ? threadId : 1U) || observed.m_nReaders != 0)
        abort();
    const LockInfo_t desired = {0, 0};
    // Release the protected data before making the lock available.
    if (!AssignIf(desired, observed))
        abort();
    --m_nWriters;
}
