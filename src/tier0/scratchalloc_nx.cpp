// Hidden Android scratch allocations: same-thread LIFO, stable nested pointers.
#if !defined(__ANDROID__) || !defined(__aarch64__)
#error Android ARM64 only
#endif
#include "tier0/mem.h"
#include "scratchalloc_core_nx.h"

namespace
{
hidden_nx_scratch::Scratch &ModuleScratch()
{
    // Retain the key and destructor callback for the resident game module.
    // Dynamic unload with live worker threads is not supported.
    static auto *scratch = new hidden_nx_scratch::Scratch();
    return *scratch;
}
}

void *MemAllocScratch(int size)
{
    return ModuleScratch().Allocate(size);
}

void MemFreeScratch()
{
    ModuleScratch().Release();
}
