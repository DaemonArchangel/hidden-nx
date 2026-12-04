// Android ARM64 CThread lifecycle, using the pinned wrapper pthread bridge.
// Preserve the existing Hidden object layout and virtual method signatures.
#if !defined(__ANDROID__) || !defined(__aarch64__)
#error Android ARM64 only
#endif
#include "tier0/threadtools.h"
#include <pthread.h>
#include <sched.h>
#include <time.h>
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

static_assert(sizeof(pthread_t) == 8, "wrapper pthread handle ABI");

namespace
{
CThreadLocalBase &CurrentThreadSlot()
{
    static CThreadLocalBase slot;
    return slot;
}

void ChangeFlags(unsigned *flags, unsigned clear, unsigned set)
{
    unsigned old = __atomic_load_n(flags, __ATOMIC_ACQUIRE);
    while (!__atomic_compare_exchange_n(flags, &old, (old & ~clear) | set,
                                        false, __ATOMIC_ACQ_REL, __ATOMIC_ACQUIRE))
    {
    }
}

uint64 NowMilliseconds()
{
    timespec now = {};
    if (clock_gettime(CLOCK_MONOTONIC, &now) != 0)
        abort();
    return uint64(now.tv_sec) * 1000ULL + uint64(now.tv_nsec) / 1000000ULL;
}
}

CThread::CThread()
    : m_threadId(0), m_nSuspendCount(0), m_SuspendEvent(true),
      m_SuspendEventSignal(true), m_result(0), m_szName{},
      m_pStackBase(nullptr), m_flags(0)
{
}

CThread::~CThread()
{
    // A derived object must negotiate thread exit before destruction.
    // Do not detach a thread that could continue using destroyed fields.
    if (IsAlive() || !Join())
        abort();
}

const char *CThread::GetName()
{
    m_Lock.Lock();
    if (!m_szName[0])
        snprintf(m_szName, sizeof(m_szName), "Thread(%p)", static_cast<void *>(this));
    m_Lock.Unlock();
    return m_szName;
}

void CThread::SetName(const char *name)
{
    m_Lock.Lock();
    strncpy(m_szName, name ? name : "", sizeof(m_szName) - 1);
    m_szName[sizeof(m_szName) - 1] = '\0';
    m_Lock.Unlock();
}

bool CThread::Start(unsigned stackBytes)
{
    // The pinned wrapper currently ignores attributes and creates a 1 MiB
    // stack. Reject larger requests instead of silently promising that size.
    if (stackBytes > 1024U * 1024U)
        return false;

    m_Lock.Lock();
    if (__atomic_load_n(&m_flags, __ATOMIC_ACQUIRE) & (NX_ACTIVE | NX_STARTING | NX_JOINING))
    {
        m_Lock.Unlock();
        return false;
    }
    if (m_threadId)
    {
        m_Lock.Unlock();
        if (!Join())
            return false;
        m_Lock.Lock();
        if (m_threadId || (__atomic_load_n(&m_flags, __ATOMIC_ACQUIRE) &
                           (NX_ACTIVE | NX_STARTING | NX_JOINING)))
        {
            m_Lock.Unlock();
            return false;
        }
    }

    CThreadEvent ready;
    bool initialized = false;
    struct StartContext
    {
        ThreadInit_t init;
        ThreadProc_t proc;
    };
    StartContext context = {{this, &ready, &initialized}, GetThreadProc()};
    __atomic_store_n(&m_result, 0, __ATOMIC_RELEASE);
    m_pStackBase = nullptr;
    m_nSuspendCount = 0;
    m_SuspendEvent.Reset();
    m_SuspendEventSignal.Reset();
    ChangeFlags(&m_flags, 0, NX_ACTIVE | NX_STARTING);

    const int rc = pthread_create(&m_threadId, nullptr,
        [](void *arg) -> void * {
            auto *ctx = static_cast<StartContext *>(arg);
            ThreadProc_t proc = ctx->proc;
            unsigned result = proc(&ctx->init);
            return reinterpret_cast<void *>(static_cast<uintptr_t>(result));
        }, &context);
    if (rc != 0)
    {
        m_threadId = 0;
        ChangeFlags(&m_flags, NX_ACTIVE | NX_STARTING, 0);
        m_Lock.Unlock();
        return false;
    }
    m_Lock.Unlock();

    // The child copies the initialization context before signaling ready.
    // Never time out while it still has a pointer into this stack frame.
    if (!WaitForCreateComplete(&ready))
        abort();
    ChangeFlags(&m_flags, NX_STARTING, 0);
    if (!initialized)
    {
        if (!Join())
            abort();
        return false;
    }
    return true;
}

bool CThread::IsAlive()
{
    return (__atomic_load_n(&m_flags, __ATOMIC_ACQUIRE) & NX_ACTIVE) != 0;
}

bool CThread::Join(unsigned timeout)
{
    m_Lock.Lock();
    if (!m_threadId)
    {
        m_Lock.Unlock();
        return true;
    }
    if (m_threadId == pthread_self() ||
        (__atomic_load_n(&m_flags, __ATOMIC_ACQUIRE) & (NX_STARTING | NX_JOINING)))
    {
        m_Lock.Unlock();
        return false;
    }
    const pthread_t handle = m_threadId;
    ChangeFlags(&m_flags, 0, NX_JOINING);
    m_Lock.Unlock();

    if (timeout != TT_INFINITE)
    {
        const uint64 deadline = NowMilliseconds() + timeout;
        while (IsAlive())
        {
            if (NowMilliseconds() >= deadline)
            {
                ChangeFlags(&m_flags, NX_JOINING, 0);
                return false;
            }
            Sleep(1);
        }
    }
    // No timed-join primitive in the pinned bridge. Once Run/Cleanup finish,
    // pthread_join can still wait for final pthread/TLS teardown.
    const int rc = pthread_join(handle, nullptr);
    m_Lock.Lock();
    if (rc == 0)
        m_threadId = 0;
    ChangeFlags(&m_flags, NX_JOINING, 0);
    m_Lock.Unlock();
    return rc == 0;
}

int CThread::GetResult()
{
    return __atomic_load_n(&m_result, __ATOMIC_ACQUIRE);
}

CThread *CThread::GetCurrentCThread()
{
    return static_cast<CThread *>(CurrentThreadSlot().Get());
}

void CThread::Yield()
{
    sched_yield();
}

void CThread::Sleep(unsigned duration)
{
    if (duration == 0)
    {
        Yield();
        return;
    }
    timespec remaining = {static_cast<time_t>(duration / 1000U),
                          static_cast<long>(duration % 1000U) * 1000000L};
    timespec interrupted = {};
    while (nanosleep(&remaining, &interrupted) != 0 && errno == EINTR)
        remaining = interrupted;
}

bool CThread::Init()
{
    return true;
}

void CThread::OnExit()
{
}

void CThread::Cleanup()
{
    CurrentThreadSlot().Set(nullptr);
    ChangeFlags(&m_flags, NX_ACTIVE, 0);
}

bool CThread::WaitForCreateComplete(CThreadEvent *event)
{
    return event->Wait(TT_INFINITE);
}

CThread::ThreadProc_t CThread::GetThreadProc()
{
    return &CThread::ThreadProc;
}

bool CThread::IsThreadRunning()
{
    return IsAlive();
}

unsigned __stdcall CThread::ThreadProc(void *arg)
{
    const ThreadInit_t init = *static_cast<ThreadInit_t *>(arg);
    CThread *self = init.pThread;
    // Wait for the creator to publish the pthread handle before Init().
    self->m_Lock.Lock();
    self->m_Lock.Unlock();
    CurrentThreadSlot().Set(self);
    self->m_pStackBase = const_cast<ThreadInit_t *>(&init);
    const bool initialized = self->Init();
    *init.pfInitSuccess = initialized;
    init.pInitCompleteEvent->Set();

    int result = -1;
    if (initialized)
    {
        result = self->Run();
        self->OnExit();
    }
    __atomic_store_n(&self->m_result, result, __ATOMIC_RELEASE);
    self->Cleanup();
    return static_cast<unsigned>(result);
}
