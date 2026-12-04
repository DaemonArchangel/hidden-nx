// Android ARM64 implementation of Hidden's blocking reader/writer lock.
// Preserve the existing inline constructor and reader paths and object layout.
#if !defined(__ANDROID__) || !defined(__aarch64__)
#error Android ARM64 only
#endif

#include "tier0/threadtools.h"

void CThreadRWLock::WaitForRead()
{
    // Called with m_mutex held. Register before releasing it so the
    // last writer cannot miss a waiting reader.
    ++m_nPendingReaders;
    do
    {
        m_mutex.Unlock();
        m_CanRead.Wait();
        m_mutex.Lock();
    }
    while (m_nWriters != 0);
    --m_nPendingReaders;
}

void CThreadRWLock::LockForWrite()
{
    m_mutex.Lock();
    const bool mustWait = m_nWriters != 0 || m_nActiveReaders != 0;
    ++m_nWriters;
    // Once a writer is queued, new readers must wait.
    m_CanRead.Reset();
    m_mutex.Unlock();

    // The existing auto-reset write event transfers ownership to one writer.
    if (mustWait)
        m_CanWrite.Wait();
}

void CThreadRWLock::UnlockWrite()
{
    m_mutex.Lock();
    --m_nWriters;
    if (m_nWriters != 0)
        m_CanWrite.Set();
    else if (m_nPendingReaders != 0)
        m_CanRead.Set();
    m_mutex.Unlock();
}
