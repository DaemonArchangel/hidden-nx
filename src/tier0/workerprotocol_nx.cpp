// Android ARM64 worker-side request/reply protocol for Hidden's CWorkerThread.
// Keep the Hidden functor parameter and event layout; do not call donor methods
// compiled for a different CThread/CWorkerThread layout.
#if !defined(__ANDROID__) || !defined(__aarch64__)
#error Android ARM64 only
#endif

#include "tier0/threadtools.h"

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
    m_Param = 0;
    m_pParamFunctor = nullptr;
    m_ReturnVal = static_cast<int>(result);
    m_EventSend.Reset();
    m_EventComplete.Set();
}
