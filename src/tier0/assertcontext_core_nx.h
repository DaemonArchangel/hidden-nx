// Thread-private pending assertion context; avoid native C++ TLS because
// the Android compatibility loader has its own pthread key bridge.
#pragma once
#include <pthread.h>
#include <stdlib.h>
#include <new>

namespace hidden_nx_assert
{
struct Context
{
    int type;
    const char *file;
    int line;
};

class ContextStore
{
public:
    ContextStore()
    {
        if (pthread_key_create(&key_, &free) != 0)
            abort();
    }
    // Destruction requires all worker threads to have finished.
    ~ContextStore()
    {
        free(pthread_getspecific(key_));
        if (pthread_key_delete(key_) != 0)
            abort();
    }
    ContextStore(const ContextStore &) = delete;
    ContextStore &operator=(const ContextStore &) = delete;

    void Set(Context context)
    {
        auto *slot = static_cast<Context *>(pthread_getspecific(key_));
        if (!slot)
        {
            void *raw = malloc(sizeof(Context));
            if (!raw)
                abort();
            slot = new (raw) Context{};
            if (pthread_setspecific(key_, slot) != 0)
            {
                free(slot);
                abort();
            }
        }
        *slot = context;
    }

    // Consume the pending location before formatting or invoking a sink.
    // Later messages on this thread must not inherit a stale assertion.
    Context Take()
    {
        auto *slot = static_cast<Context *>(pthread_getspecific(key_));
        if (!slot)
            return {};
        Context result = *slot;
        *slot = {};
        return result;
    }

private:
    pthread_key_t key_{};
};

template <typename Callback>
class CallbackSlot
{
public:
    void Set(Callback callback)
    {
        __atomic_store_n(&callback_, callback, __ATOMIC_RELEASE);
    }
    Callback Get() const
    {
        return __atomic_load_n(&callback_, __ATOMIC_ACQUIRE);
    }
private:
    Callback callback_ = nullptr;
};
}
