#include "../../../../src/tier0/scratchalloc_core_nx.h"
#include <cassert>
#include <cstdio>
#include <cstring>
#include <thread>

int main()
{
    hidden_nx_scratch::Scratch scratch;
    auto *outer = static_cast<unsigned char *>(scratch.Allocate(64));
    assert(reinterpret_cast<uintptr_t>(outer) % alignof(max_align_t) == 0);
    memset(outer, 0xa5, 64);
    auto *large = static_cast<unsigned char *>(scratch.Allocate(2 * 1024 * 1024));
    memset(large, 0x3c, 2 * 1024 * 1024);
    for (unsigned i = 0; i < 64; ++i)
        assert(outer[i] == 0xa5);
    scratch.Release();
    auto *zero = static_cast<unsigned char *>(scratch.Allocate(0));
    *zero = 7;
    scratch.Release();

    std::thread worker([&] {
        auto *local = static_cast<unsigned char *>(scratch.Allocate(64));
        assert(local != outer);
        memset(local, 0x11, 64);
        auto *nested = static_cast<unsigned char *>(scratch.Allocate(128));
        memset(nested, 0x22, 128);
        scratch.Release();
        for (unsigned i = 0; i < 64; ++i)
            assert(local[i] == 0x11);
        // Leave one allocation for the pthread key destructor.
    });
    worker.join();
    for (unsigned i = 0; i < 64; ++i)
        assert(outer[i] == 0xa5);
    scratch.Release();
    for (unsigned i = 0; i < 1000; ++i)
    {
        scratch.Allocate(13);
        scratch.Release();
    }
    std::puts("scratch alignment, nesting, pointer stability and thread cleanup PASS");
}
