// Stack-scoped callback metadata without native C++ TLS or per-call heap use.
#pragma once
#include <pthread.h>
#include <stdlib.h>

namespace hidden_nx_spew
{
template <typename Metadata>
class CallbackContext
{
public:
    CallbackContext()
    {
        if (pthread_key_create(&key_, nullptr) != 0)
            abort();
    }
    // All users must be joined before destruction.
    ~CallbackContext()
    {
        if (Get() || pthread_key_delete(key_) != 0)
            abort();
    }
    CallbackContext(const CallbackContext &) = delete;
    CallbackContext &operator=(const CallbackContext &) = delete;

    const Metadata *Get() const
    {
        return static_cast<const Metadata *>(pthread_getspecific(key_));
    }

    class Scope
    {
    public:
        Scope(CallbackContext &owner, const Metadata &metadata)
            : owner_(owner), entered_(!owner.Get())
        {
            if (entered_ && pthread_setspecific(owner_.key_, &metadata) != 0)
                abort();
        }
        ~Scope()
        {
            if (entered_ && pthread_setspecific(owner_.key_, nullptr) != 0)
                abort();
        }
        Scope(const Scope &) = delete;
        Scope &operator=(const Scope &) = delete;
        bool Entered() const { return entered_; }
    private:
        CallbackContext &owner_;
        bool entered_;
    };

private:
    pthread_key_t key_{};
};
}
