// Android ARM64 events for Hidden's own synchronization objects.
#if !defined(__ANDROID__) || !defined(__aarch64__)
#error Android ARM64 only
#endif

#include "tier0/threadtools.h"
#include <errno.h>
#include <stdlib.h>
#include <time.h>

static_assert(sizeof(pthread_mutex_t) == 40, "wrapper mutex storage contract");
static_assert(sizeof(pthread_cond_t) == 48, "wrapper condition storage contract");
static_assert(ETIMEDOUT == 110, "wrapper translates bionic timeout to 110");

namespace
{
void CheckResult(int result)
{
    if (result != 0)
        abort();
}

uint64 MonotonicMilliseconds()
{
    timespec now = {};
    CheckResult(clock_gettime(CLOCK_MONOTONIC, &now));
    return uint64(now.tv_sec) * 1000ULL + uint64(now.tv_nsec) / 1000000ULL;
}

timespec RealtimeDeadline(unsigned milliseconds)
{
    timespec now = {};
    CheckResult(clock_gettime(CLOCK_REALTIME, &now));
    const uint64 ns = uint64(now.tv_nsec) + uint64(milliseconds) * 1000000ULL;
    now.tv_sec += ns / 1000000000ULL;
    now.tv_nsec = ns % 1000000000ULL;
    return now;
}
}

CThreadSyncObject::CThreadSyncObject()
    : m_Mutex(), m_Condition(), m_bInitalized(false), m_cSet(0),
      m_bManualReset(false), m_bWakeForEvent(false)
{
}

CThreadSyncObject::~CThreadSyncObject()
{
    // As with the original interface, the caller must have stopped waiters.
    if (m_bInitalized)
    {
        CheckResult(pthread_cond_destroy(&m_Condition));
        CheckResult(pthread_mutex_destroy(&m_Mutex));
        m_bInitalized = false;
    }
}

bool CThreadSyncObject::operator!() const
{
    return !m_bInitalized;
}

void CThreadSyncObject::AssertUseable()
{
    if (!m_bInitalized)
        abort();
}

bool CThreadSyncObject::Wait(uint32 timeout)
{
    AssertUseable();
    const bool infinite = timeout == TT_INFINITE;
    const uint64 deadline = infinite ? 0 : MonotonicMilliseconds() + timeout;
    CheckResult(pthread_mutex_lock(&m_Mutex));
    while (m_cSet == 0)
    {
        if (timeout == 0)
            break;

        int result;
        if (infinite)
        {
            result = pthread_cond_wait(&m_Condition, &m_Mutex);
        }
        else
        {
            const uint64 now = MonotonicMilliseconds();
            if (now >= deadline)
                break;
            const uint64 remaining = deadline - now;
            // The pinned wrapper rebases realtime/monotonic abstimes using
            // a one-day heuristic. Keep individual waits well below that.
            const timespec until = RealtimeDeadline(
                static_cast<unsigned>(remaining > 60000ULL ? 60000ULL : remaining));
            result = pthread_cond_timedwait(&m_Condition, &m_Mutex, &until);
        }
        if (result != 0 && result != ETIMEDOUT && result != EINTR)
            abort();
        // A wakeup alone is not a signal: recheck state under the mutex.
    }
    const bool signaled = m_cSet != 0;
    if (signaled && !m_bManualReset)
        m_cSet = 0;
    CheckResult(pthread_mutex_unlock(&m_Mutex));
    return signaled;
}

CThreadEvent::CThreadEvent(bool manualReset)
{
    CheckResult(pthread_mutex_init(&m_Mutex, nullptr));
    CheckResult(pthread_cond_init(&m_Condition, nullptr));
    m_bManualReset = manualReset;
    m_bInitalized = true;
}

bool CThreadEvent::Set()
{
    AssertUseable();
    CheckResult(pthread_mutex_lock(&m_Mutex));
    m_cSet = 1;
    if (m_bManualReset)
        CheckResult(pthread_cond_broadcast(&m_Condition));
    else
        CheckResult(pthread_cond_signal(&m_Condition));
    CheckResult(pthread_mutex_unlock(&m_Mutex));
    return true;
}

bool CThreadEvent::Reset()
{
    AssertUseable();
    CheckResult(pthread_mutex_lock(&m_Mutex));
    m_cSet = 0;
    CheckResult(pthread_mutex_unlock(&m_Mutex));
    return true;
}

bool CThreadEvent::Check()
{
    return Wait(0);
}

bool CThreadEvent::Wait(uint32 timeout)
{
    return CThreadSyncObject::Wait(timeout);
}
