// Android ARM64 request/reply protocol for Hidden's CWorkerThread.
// Keep the Hidden functor parameter and event layout; do not call donor methods
// compiled for a different CThread/CWorkerThread layout.
#if !defined(__ANDROID__) || !defined(__aarch64__)
#error Android ARM64 only
#endif

#include "tier0/threadtools.h"
#include <time.h>
#include <stdlib.h>

namespace
{
uint64 WorkerMilliseconds()
{
    timespec now = {};
    if (clock_gettime(CLOCK_MONOTONIC, &now) != 0)
        abort();
    return uint64(now.tv_sec) * 1000ULL + uint64(now.tv_nsec) / 1000000ULL;
}
}

// Android caller protocol: one controlling caller and one worker. A timed
// out request remains outstanding until WaitForReply consumes its result.
// The caller must retain its functor and coordinate Start/Join with calls.
// The pinned wrapper has no real priority bridge; do not pretend to boost.
int CWorkerThread::CallWorker(unsigned param, unsigned timeout, bool boost,
                              CFunctor *functor)
{
    (void)boost;
    if (GetCurrentCThread() == this)
        return WTCR_FAIL;
    m_Lock.Lock();
    if (!IsAlive())
    {
        m_Lock.Unlock();
        return WTCR_THREAD_GONE;
    }
    if (m_EventSend.Check() || m_EventComplete.Check())
    {
        m_Lock.Unlock();
        return WTCR_FAIL;
    }
    m_Param = param;
    m_pParamFunctor = functor;
    m_EventSend.Set();
    m_Lock.Unlock();
    return WaitForReply(timeout);
}

int CWorkerThread::WaitForReply(unsigned timeout)
{
    if (GetCurrentCThread() == this)
        return WTCR_FAIL;
    const bool infinite = timeout == TT_INFINITE;
    const uint64 deadline = infinite ? 0 : WorkerMilliseconds() + timeout;
    for (;;)
    {
        m_Lock.Lock();
        // A reply published immediately before worker exit still wins.
        if (m_EventComplete.Check())
        {
            const int result = m_ReturnVal;
            m_EventComplete.Reset();
            m_Lock.Unlock();
            return result;
        }
        if (!IsAlive())
        {
            // Cleanup has published the inactive state; no worker code can
            // still access the request. Lifecycle changes are caller-owned.
            m_EventSend.Reset();
            m_Param = 0;
            m_pParamFunctor = nullptr;
            m_Lock.Unlock();
            return WTCR_THREAD_GONE;
        }
        if (!m_EventSend.Check())
        {
            m_Lock.Unlock();
            return WTCR_FAIL;
        }
        m_Lock.Unlock();
        // Poll liveness even for infinite waits: worker exit is not a reply.
        unsigned slice = 10;
        if (!infinite)
        {
            const uint64 now = WorkerMilliseconds();
            if (now >= deadline)
                return WTCR_TIMEOUT;
            const uint64 remaining = deadline - now;
            if (remaining < slice)
                slice = static_cast<unsigned>(remaining);
        }
        m_EventComplete.Wait(slice);
    }
}


CWorkerThread::CWorkerThread()
    : m_EventSend(true), m_EventComplete(true), m_Param(0),
      m_pParamFunctor(nullptr), m_ReturnVal(0)
{
}

bool CWorkerThread::WaitForCall(unsigned *result)
{
    return WaitForCall(TT_INFINITE, result);
}

bool CWorkerThread::WaitForCall(unsigned timeout, unsigned *result)
{
    if (!m_EventSend.Wait(timeout))
        return false;
    if (result)
        *result = m_Param;
    return true;
}

bool CWorkerThread::PeekCall(unsigned *param, CFunctor **paramFunctor)
{
    // The send event is manual-reset; observing it does not consume a call.
    if (!m_EventSend.Check())
        return false;
    if (param)
        *param = m_Param;
    if (paramFunctor)
        *paramFunctor = m_pParamFunctor;
    return true;
}

unsigned CWorkerThread::GetCallParam(CFunctor **paramFunctor) const
{
    if (paramFunctor)
        *paramFunctor = m_pParamFunctor;
    return m_Param;
}

CThreadEvent &CWorkerThread::GetCallHandle()
{
    return m_EventSend;
}

void CWorkerThread::Reply(unsigned result)
{
    // The worker publishes the result before signaling completion. The
    // event mutex supplies the release/acquire synchronization with the caller.
    m_Lock.Lock();
    if (!m_EventSend.Check() || m_EventComplete.Check())
        abort();
    m_Param = 0;
    m_pParamFunctor = nullptr;
    m_ReturnVal = static_cast<int>(result);
    m_EventSend.Reset();
    m_EventComplete.Set();
    m_Lock.Unlock();
}
