// Android ARM64 implementation of Hidden's unnamespaced TLS class.
// The engine implements GenericThreadLocals::CThreadLocalBase instead.
#if !defined(__ANDROID__) || !defined(__aarch64__)
#error This translation unit is for Android ARM64 only.
#endif

#include "tier0/threadtools.h"
#include <pthread.h>
#include <stdlib.h>

static_assert(sizeof(pthread_key_t) == 4, "Android wrapper expects a 32-bit TLS key");

namespace
{
void CheckTLSResult(int result, const char *operation)
{
    if (result != 0)
    {
        // Never continue with an invalid key or silently lose thread state.
        Error("Hidden Android TLS: %s failed (%d)\n", operation, result);
        abort();
    }
}
}

CThreadLocalBase::CThreadLocalBase()
{
    CheckTLSResult(pthread_key_create(&m_index, NULL), "pthread_key_create");
}

CThreadLocalBase::~CThreadLocalBase()
{
    CheckTLSResult(pthread_key_delete(m_index), "pthread_key_delete");
}

void *CThreadLocalBase::Get() const
{
    return pthread_getspecific(m_index);
}

void CThreadLocalBase::Set(void *value)
{
    CheckTLSResult(pthread_setspecific(m_index, value), "pthread_setspecific");
}
