// Source-style case-insensitive group verbosity with synchronized updates.
#pragma once
#include <pthread.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <new>

namespace hidden_nx_spew
{
class Groups
{
    struct Entry
    {
        Entry *next;
        int level;
        char *Name() { return reinterpret_cast<char *>(this + 1); }
    };

    class Guard
    {
    public:
        explicit Guard(pthread_mutex_t &mutex) : mutex_(mutex)
        {
            if (pthread_mutex_lock(&mutex_) != 0)
                abort();
        }
        ~Guard()
        {
            if (pthread_mutex_unlock(&mutex_) != 0)
                abort();
        }
        Guard(const Guard &) = delete;
        Guard &operator=(const Guard &) = delete;
    private:
        pthread_mutex_t &mutex_;
    };

public:
    Groups()
    {
        if (pthread_mutex_init(&mutex_, nullptr) != 0)
            abort();
    }
    // Caller must join all users before destruction. The module singleton
    // intentionally persists for the lifetime of the payload.
    ~Groups()
    {
        while (head_)
        {
            Entry *next = head_->next;
            free(head_);
            head_ = next;
        }
        if (pthread_mutex_destroy(&mutex_) != 0)
            abort();
    }
    Groups(const Groups &) = delete;
    Groups &operator=(const Groups &) = delete;

    bool Activate(const char *name, int level)
    {
        if (!name || !*name)
            return false;
        Guard lock(mutex_);
        if (name[0] == '*' && name[1] == '\0')
        {
            defaultLevel_ = level;
            return true;
        }
        for (Entry *entry = head_; entry; entry = entry->next)
        {
            if (strcasecmp(entry->Name(), name) == 0)
            {
                entry->level = level;
                return true;
            }
        }
        const size_t length = strlen(name);
        if (length > SIZE_MAX - sizeof(Entry) - 1)
            return false;
        void *raw = malloc(sizeof(Entry) + length + 1);
        if (!raw)
            return false;
        auto *entry = new (raw) Entry{head_, level};
        memcpy(entry->Name(), name, length + 1);
        head_ = entry;
        return true;
    }

    bool Active(const char *name, int level)
    {
        Guard lock(mutex_);
        if (name)
            for (Entry *entry = head_; entry; entry = entry->next)
                if (strcasecmp(entry->Name(), name) == 0)
                    return entry->level >= level;
        return defaultLevel_ >= level;
    }

private:
    pthread_mutex_t mutex_{};
    Entry *head_ = nullptr;
    int defaultLevel_ = 0;
};
}
