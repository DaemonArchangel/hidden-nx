// Thread-private LIFO scratch storage, also compiled by host regression.
#pragma once
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>
#include <new>
#include <pthread.h>

namespace hidden_nx_scratch
{
struct alignas(max_align_t) Block
{
    Block *previous;
};

inline void DestroyBlocks(void *value)
{
    auto *block = static_cast<Block *>(value);
    while (block)
    {
        Block *previous = block->previous;
        free(block);
        block = previous;
    }
}

class Scratch
{
public:
    Scratch()
    {
        if (pthread_key_create(&key_, &DestroyBlocks) != 0)
            abort();
    }

    // The caller must have joined every other user before destruction.
    // The game-module singleton intentionally stays alive until process exit.
    ~Scratch()
    {
        DestroyBlocks(pthread_getspecific(key_));
        if (pthread_key_delete(key_) != 0)
            abort();
    }
    Scratch(const Scratch &) = delete;
    Scratch &operator=(const Scratch &) = delete;

    void *Allocate(int size)
    {
        if (size < 0)
            abort();
        const size_t bytes = size == 0 ? 1 : static_cast<size_t>(size);
        if (bytes > SIZE_MAX - sizeof(Block))
            abort();
        void *raw = malloc(sizeof(Block) + bytes);
        if (!raw)
            abort();
        auto *block = new (raw) Block{static_cast<Block *>(pthread_getspecific(key_))};
        if (pthread_setspecific(key_, block) != 0)
        {
            free(block);
            abort();
        }
        // malloc plus an aligned header provides natural max_align_t alignment.
        return block + 1;
    }

    void Release()
    {
        auto *block = static_cast<Block *>(pthread_getspecific(key_));
        if (!block)
            abort();
        if (pthread_setspecific(key_, block->previous) != 0)
            abort();
        free(block);
    }

private:
    pthread_key_t key_;
};
}
